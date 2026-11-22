import pytest
from sqlalchemy import select

from app import variants
from app.jobs import JobFailed
from app.llm import LLMError
from app.models import Job, JobKind, Submission, SubmissionKind, VariantAttempt
from app.variants import measure, parse, similarity, size_problem
from tests.fakes import THREE, FakeLLM, FakeSandbox, cases, ran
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
        (answer(tests=[{"input": "1"}] * 8), "needs an input and an expected_output"),
        (answer(tests=cases([(1, 2, 3)] * 8)), "same input"),
    ],
)
def test_answers_that_cant_be_used(broken, message):
    with pytest.raises(ValueError, match=message):
        parse(broken)


def test_parsing_ends_each_input_with_a_newline():
    candidate = parse(answer(title="  Sum of three "))

    assert candidate.title == "Sum of three"
    assert candidate.tests[0] == ("1 2 3\n", "6\n")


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
    # Its solution ran on its tests once, and goes in the queue as a check like any other
    assert sandbox.calls[0]["source"] == THREE.strip()
    check = sqlite_db.scalar(select(Submission).where(Submission.variant_id == new.id))
    assert (check.kind, check.user_id) == (SubmissionKind.solution_check, None)
    job = sqlite_db.scalar(select(Job).where(Job.subject_id == check.id))
    assert job.kind == JobKind.grade


def test_a_rejected_candidate_is_logged_and_the_model_told_why(sqlite_db, variant):
    wrong = answer(tests=[*cases([(1, 2, 3)] + [(n, 0, 0) for n in range(1, 8)])])
    wrong["tests"][2]["expected_output"] = "99\n"
    llm = FakeLLM(wrong, answer())

    variants.generate(sqlite_db, variant.problem_id, FakeSandbox(), llm)

    first, second = attempts(sqlite_db, variant.problem_id)
    assert not first.accepted
    assert first.reason == (
        "for test 3 (input '2 0 0') its solution printed '2' but the test expects '99'"
    )
    assert second.accepted
    assert "Your last variant was rejected because for test 3" in llm.prompts[1]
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
        (answer(), FakeSandbox(lambda stdin: ran(status="Time Limit Exceeded")), "time limit"),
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
    second = FakeLLM(answer(), answer(title="Sum of four", statement="Add up four integers."))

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
