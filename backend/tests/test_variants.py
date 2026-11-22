import pytest
from sqlalchemy import select

from app import variants
from app.jobs import JobFailed
from app.llm import LLMError
from app.models import Job, JobKind, Submission, SubmissionKind, VariantAttempt
from app.variants import measure, parse, similarity, size_problem
from tests.fakes import THREE, FakeLLM, FakeSandbox, adds, cases, ran
from tests.fakes import variant_answer as answer


def attempts(db, problem_id: int) -> list[VariantAttempt]:
    return db.scalars(
        select(VariantAttempt)
        .where(VariantAttempt.problem_id == problem_id)
        .order_by(VariantAttempt.id)
    ).all()


def test_measuring_ignores_formatting_and_counts_branches():
    tidy = measure("python", "n = int(input())\nif n > 0:\n    print(n)\n")
    squashed = measure("python", "n=int(input())\nif n>0:\n  print(n)")
    loopy = measure("python", "for i in range(3):\n    if i:\n        print(i)\n")

    assert tidy == squashed
    assert (tidy.complexity, loopy.complexity) == (2, 3)
    assert measure("cpp", "int main() { return 0; }").complexity == 1


@pytest.mark.parametrize(
    ("tokens", "complexity", "too_far"),
    [
        (100, 4, None),
        (129, 5, None),  # 30% more tokens, 1 more branch
        (131, 4, "length"),
        (69, 4, "length"),
        (100, 7, "complexity"),
    ],
)
def test_size_must_be_within_about_thirty_percent(tokens, complexity, too_far):
    problem = size_problem(variants.Size(100, 4), variants.Size(tokens, complexity))

    assert (problem is None) == (too_far is None)
    if too_far:
        assert f"solution's {too_far}" in problem


def test_short_solutions_get_some_slack():
    assert size_problem(variants.Size(20, 1), variants.Size(38, 3)) is None
    assert size_problem(variants.Size(20, 1), variants.Size(45, 1)) is not None


def test_similarity_ignores_case_and_spacing():
    assert similarity("Print the SUM\nof two  numbers", "print the sum of two numbers") == 1
    assert similarity("Print the sum of two numbers", "Find the largest of three values") < 0.5


def test_renamed_variables_and_numbers_still_count_as_the_same_statement():
    base = "Read two integers x and y (1 <= x, y <= 1000) and print x + y."
    renamed = "Read two integers m and n (1 <= m, n <= 5000) and print m + n."
    assert similarity(base, renamed) == 1
    assert similarity(base, "Read a word and print it backwards, one letter per line.") < 0.6


@pytest.mark.parametrize(
    ("broken", "message"),
    [
        ([], "wasn't a JSON object"),
        ({**answer(), "solution": "  "}, "no solution"),
        (answer(tests=cases([(1, 2, 3)])), "needs 8 to 12 tests"),
        (answer(tests=[{"output": "1"}] * 8), "needs an input"),
        (answer(tests=[{"input": "1"}] * 8), "same input"),
        ({**answer(), "check": ""}, "no check"),
        (answer(tests=cases([(1, 2, 3)] * 8)), "same input"),
    ],
)
def test_answers_that_cant_be_used(broken, message):
    with pytest.raises(ValueError, match=message):
        parse(broken, with_check=True)


def test_parsing_keeps_only_the_inputs_and_ends_each_with_a_newline():
    candidate = parse(answer(title="  Sum of three "), with_check=True)

    assert candidate.title == "Sum of three"
    # The model's expected outputs are ignored: they come from running the solution
    assert candidate.tests[0] == ("1 2 3\n", "")
    assert candidate.check.startswith("print(sum(")


def test_a_good_candidate_becomes_a_variant_waiting_for_approval(sqlite_db, variant):
    sandbox = FakeSandbox()

    variants.generate(sqlite_db, variant.problem_id, sandbox, FakeLLM(answer()))

    problem = variant.problem
    new = problem.variants[-1]
    assert (new.number, new.title, new.approved) == (1, "Sum of three", False)
    assert new.solution_language == "python"
    # The original has one sample, so the variant's first test is its sample
    assert [test.sample for test in new.tests] == [True] + [False] * 5
    # Its last two tests' inputs are kept for the viva rather than as hidden tests
    assert len(new.viva_inputs) == 2
    assert not set(new.viva_inputs) & {test.input for test in new.tests}
    [attempt] = attempts(sqlite_db, problem.id)
    assert (attempt.accepted, attempt.variant_id, attempt.reason) == (True, new.id, None)
    assert attempt.tokens == measure("python", THREE).tokens
    # Its expected outputs are what its solution printed
    assert [test.expected_output for test in new.tests][:2] == ["6\n", "0\n"]
    # Its solution ran on its tests, then the brute-force one, and the solution goes in the
    # queue as a check like any other
    assert [call["source"] for call in sandbox.calls[:2]] == [
        THREE.strip(),
        "print(sum(map(int, input().split())))",
    ]
    check = sqlite_db.scalar(select(Submission).where(Submission.variant_id == new.id))
    assert (check.kind, check.user_id) == (SubmissionKind.solution_check, None)
    job = sqlite_db.scalar(select(Job).where(Job.subject_id == check.id))
    assert job.kind == JobKind.grade


FOUR = answer(
    title="Sum of four",
    statement="Add up four integers.",
    solution="a, b, c, d = map(int, input().split())\nprint(a + b + c + d)\n",
    tests=cases([(n, 1, 2, 3) for n in range(8)]),
)


class TwoPrograms(FakeSandbox):
    """Runs `wrong` (any source with "wrong" in it) as a program that adds 1 to the sum."""

    def run_tests(self, language, source, inputs, **limits):
        if "wrong" in source:
            self.program = lambda stdin: ran(f"{sum(map(int, stdin.split())) + 1}\n")
        else:
            self.program = adds
        return super().run_tests(language, source, inputs, **limits)


def test_a_rejected_candidate_is_logged_and_the_model_told_why(sqlite_db, variant):
    wrong = answer(check="wrong = 1\n" + THREE)
    llm = FakeLLM(wrong, answer())

    variants.generate(sqlite_db, variant.problem_id, TwoPrograms(), llm)

    first, second = attempts(sqlite_db, variant.problem_id)
    assert not first.accepted
    assert first.reason == (
        "for test 1 (input '1 2 3') its solution printed '6' but its brute-force solution "
        "printed '7'"
    )
    assert second.accepted
    assert "Your last variant was rejected because for test 1" in llm.prompts[1]
    assert "rejected" not in llm.prompts[0]


@pytest.mark.parametrize(
    ("candidate", "sandbox", "reason"),
    [
        (
            answer(statement="Print the sum of two integers."),
            FakeSandbox(),
            "its statement is almost the same as V0's",
        ),
        (
            answer(solution=THREE + "".join(f"print({n} * {n})\n" for n in range(12))),
            FakeSandbox(),
            "its solution's length",
        ),
        (answer(), FakeSandbox(compile_error=ran(stderr="SyntaxError")), "didn't compile"),
        (
            answer(),
            FakeSandbox(lambda stdin: ran(status="Time Limit Exceeded")),
            "its solution failed on test 1: Time Limit Exceeded",
        ),
        ("not an object", FakeSandbox(), "wasn't a JSON object"),
    ],
)
def test_three_rejections_fail_the_job(sqlite_db, variant, candidate, sandbox, reason):
    with pytest.raises(JobFailed, match="No usable variant after 3 tries") as failed:
        variants.generate(sqlite_db, variant.problem_id, sandbox, FakeLLM(*[candidate] * 3))

    assert reason in str(failed.value)
    logged = attempts(sqlite_db, variant.problem_id)
    assert [attempt.accepted for attempt in logged] == [False] * 3
    assert all(reason in attempt.reason for attempt in logged)
    assert len(variant.problem.variants) == 1


def test_later_variants_are_told_about_the_earlier_ones(sqlite_db, variant):
    first = FakeLLM(answer())
    variants.generate(sqlite_db, variant.problem_id, FakeSandbox(), first)
    second = FakeLLM(answer(), FOUR)

    variants.generate(sqlite_db, variant.problem_id, FakeSandbox(), second)

    assert "already exist" not in first.prompts[0]
    assert "- Sum of three: Three integers x, y and z are given on one line" in second.prompts[0]
    # The second's first answer copied V1, so it was asked again
    assert "almost the same as V1's" in second.prompts[1]
    assert [v.title for v in variant.problem.variants] == [None, "Sum of three", "Sum of four"]
    assert variant.problem.variants[-1].number == 2


def test_model_failures_are_left_to_the_worker(sqlite_db, variant):
    with pytest.raises(LLMError):
        variants.generate(
            sqlite_db, variant.problem_id, FakeSandbox(), FakeLLM(LLMError("Ollama is down"))
        )

    assert attempts(sqlite_db, variant.problem_id) == []


def test_a_deleted_problem_is_skipped(sqlite_db):
    variants.generate(sqlite_db, 999, FakeSandbox(), FakeLLM())


def test_each_try_is_given_one_task_from_the_ideas(sqlite_db, variant):
    llm = FakeLLM(
        "nonsense", answer(), ideas=["Print the largest of three", "Print the product of two"]
    )

    variants.generate(sqlite_db, variant.problem_id, FakeSandbox(), llm)

    [ideas_prompt] = llm.idea_prompts
    assert "A + B" in ideas_prompt or "sum" in ideas_prompt.lower()
    assert "Write the variant for this task: Print the largest of three" in llm.prompts[0]
    assert "Write the variant for this task: Print the product of two" in llm.prompts[1]


def test_existing_variants_are_left_out_of_the_ideas(sqlite_db, variant):
    variants.generate(sqlite_db, variant.problem_id, FakeSandbox(), FakeLLM(answer()))
    llm = FakeLLM(FOUR)

    variants.generate(sqlite_db, variant.problem_id, FakeSandbox(), llm)

    assert "- Sum of three: Three integers x, y and z" in llm.idea_prompts[0]


@pytest.mark.parametrize("ideas", [ValueError("not JSON"), []])
def test_without_ideas_the_variant_is_asked_for_anyway(sqlite_db, variant, ideas):
    llm = FakeLLM(answer(), ideas=ideas)

    variants.generate(sqlite_db, variant.problem_id, FakeSandbox(), llm)

    assert "this task" not in llm.prompts[0]
    assert variant.problem.variants[-1].title == "Sum of three"


def test_a_task_that_gives_an_existing_variants_answers_is_the_same_task(sqlite_db, variant):
    variants.generate(sqlite_db, variant.problem_id, FakeSandbox(), FakeLLM(answer()))
    # Worded nothing like V1, but it adds up three numbers just the same
    reworded = answer(title="Total", statement="Your program gets a line with a trio of values.")
    llm = FakeLLM(reworded, FOUR)

    variants.generate(sqlite_db, variant.problem_id, FakeSandbox(), llm)

    first = attempts(sqlite_db, variant.problem_id)[1]
    assert first.reason == (
        "its solution gives the same answers as V1's on all of V1's tests, so it is the same "
        "task as V1 (Sum of three)"
    )
    assert variant.problem.variants[-1].title == "Sum of four"


def test_each_job_starts_on_a_different_idea(sqlite_db, variant):
    ideas = ["Sum of three", "Sum of four", "Largest"]
    variants.generate(sqlite_db, variant.problem_id, FakeSandbox(), FakeLLM(answer(), ideas=ideas))
    llm = FakeLLM(FOUR, ideas=ideas)

    variants.generate(sqlite_db, variant.problem_id, FakeSandbox(), llm)

    assert "this task: Sum of four" in llm.prompts[0]
