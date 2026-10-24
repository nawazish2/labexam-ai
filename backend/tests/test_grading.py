import pytest
from sqlalchemy import select

from app.grading import gave_up, grade, same_output, submit, verdict
from app.models import Job, JobKind, JobStatus, SubmissionKind, SubmissionStatus, Verdict
from app.sandbox import SandboxError
from tests.fakes import FakeSandbox, adds, ran

SOURCE = "a, b = map(int, input().split())\nprint(a + b)\n"


def answer(db, variant, teacher, source=SOURCE, language="python"):
    submission = submit(db, variant, teacher, SubmissionKind.teacher_run, language, source)
    db.commit()
    return submission


def test_output_comparison_ignores_spacing_but_not_content():
    assert same_output("5", "5\n")
    assert same_output("1  2\r\n3\n\n", "1 2 3")
    assert not same_output("6\n", "5\n")
    assert not same_output("5.0", "5")
    assert not same_output("", "5")


@pytest.mark.parametrize(
    ("run", "expected"),
    [
        (ran("5\n"), Verdict.passed),
        (ran("6\n"), Verdict.wrong_answer),
        (ran("5\n", status="Time Limit Exceeded"), Verdict.time_limit),
        (ran(status="Memory Limit Exceeded"), Verdict.memory_limit),
        (ran(status="Output Limit Exceeded"), Verdict.output_limit),
        (ran("5\n", status="Nonzero Exit Status"), Verdict.runtime_error),
        (ran(status="Signalled"), Verdict.runtime_error),
    ],
)
def test_verdicts(run, expected):
    assert verdict(run, "5\n") == expected


def test_submitting_queues_a_grading_job(sqlite_db, variant, teacher):
    submission = answer(sqlite_db, variant, teacher)

    assert submission.status == SubmissionStatus.queued
    job = sqlite_db.scalar(select(Job))
    assert (job.kind, job.subject_id, job.status) == (
        JobKind.grade,
        submission.id,
        JobStatus.pending,
    )


def test_every_test_runs_once_with_the_problems_limits(sqlite_db, variant, teacher):
    variant.problem.time_limit_ms, variant.problem.memory_limit_mb = 1000, 128
    submission = answer(sqlite_db, variant, teacher)
    sandbox = FakeSandbox()

    grade(sqlite_db, submission.id, sandbox)

    assert sandbox.calls == [
        {
            "language": "python",
            "source": SOURCE,
            "inputs": ["2 3\n", "10 20\n", "-4 4\n"],
            "time_limit_ms": 1000,
            "memory_limit_mb": 128,
        }
    ]
    assert submission.status == SubmissionStatus.graded
    assert (submission.passed, submission.total, submission.marks) == (2, 2, 10.0)
    assert [result.verdict for result in submission.results] == [Verdict.passed] * 3
    assert submission.graded_at is not None


def test_only_hidden_tests_give_marks(sqlite_db, variant, teacher):
    submission = answer(sqlite_db, variant, teacher)
    # Right on the sample and the first hidden test, wrong on the second
    sandbox = FakeSandbox(lambda stdin: ran("1\n") if stdin == "-4 4\n" else adds(stdin))

    grade(sqlite_db, submission.id, sandbox)

    assert (submission.passed, submission.total, submission.marks) == (1, 2, 5.0)
    by_position = {result.test_case.position: result for result in submission.results}
    assert by_position[0].verdict == Verdict.passed
    assert by_position[2].verdict == Verdict.wrong_answer
    assert by_position[2].output == "1\n"


def test_failing_only_the_sample_still_gets_full_marks(sqlite_db, variant, teacher):
    submission = answer(sqlite_db, variant, teacher)
    sandbox = FakeSandbox(lambda stdin: ran("0\n") if stdin == "2 3\n" else adds(stdin))

    grade(sqlite_db, submission.id, sandbox)

    assert submission.marks == 10.0


def test_a_compile_error_scores_zero_and_keeps_the_compiler_message(sqlite_db, variant, teacher):
    submission = answer(sqlite_db, variant, teacher, "int main() { return 0 }", "cpp")
    error = ran(status="Compile Error", stderr="main.cpp:1:23: error: expected ';'")

    grade(sqlite_db, submission.id, FakeSandbox(compile_error=error))

    assert submission.status == SubmissionStatus.compile_error
    assert (submission.passed, submission.total, submission.marks) == (0, 2, 0.0)
    assert "expected ';'" in submission.compile_output
    assert submission.results == []


def test_long_output_is_cut_short(sqlite_db, variant, teacher):
    submission = answer(sqlite_db, variant, teacher)

    grade(sqlite_db, submission.id, FakeSandbox(lambda stdin: ran("x" * 100_000)))

    assert all(len(result.output) == 4000 for result in submission.results)


def test_grading_again_replaces_the_old_results(sqlite_db, variant, teacher):
    submission = answer(sqlite_db, variant, teacher)
    grade(sqlite_db, submission.id, FakeSandbox(lambda stdin: ran("999\n")))
    assert submission.passed == 0

    grade(sqlite_db, submission.id, FakeSandbox())

    assert submission.passed == 2
    assert len(submission.results) == 3
    assert all(result.verdict == Verdict.passed for result in submission.results)


def test_a_sandbox_failure_puts_the_submission_back_in_line(sqlite_db, variant, teacher):
    submission = answer(sqlite_db, variant, teacher)

    with pytest.raises(SandboxError):
        grade(sqlite_db, submission.id, FakeSandbox(error=SandboxError("go-judge is down")))

    assert submission.status == SubmissionStatus.queued


def test_giving_up_marks_the_submission_failed(sqlite_db, variant, teacher):
    submission = answer(sqlite_db, variant, teacher)

    gave_up(sqlite_db, submission.id, "The code sandbox failed: go-judge is down")

    assert submission.status == SubmissionStatus.failed
    assert submission.error == "The code sandbox failed: go-judge is down"
    assert submission.marks is None


def test_a_submission_deleted_while_queued_is_skipped(sqlite_db, variant, teacher):
    submission = answer(sqlite_db, variant, teacher)
    sqlite_db.delete(variant.problem)
    sqlite_db.commit()
    sqlite_db.expunge_all()  # as the worker's own session would see it
    sandbox = FakeSandbox()

    grade(sqlite_db, submission.id, sandbox)

    assert sandbox.calls == []


def test_a_practice_run_uses_the_sample_tests_only(sqlite_db, variant, teacher):
    run = submit(sqlite_db, variant, teacher, SubmissionKind.sample_run, "python", SOURCE)
    sqlite_db.commit()
    sandbox = FakeSandbox()

    grade(sqlite_db, run.id, sandbox)

    assert sandbox.calls[0]["inputs"] == ["2 3\n"]
    assert (run.passed, run.total) == (1, 1)
    assert [result.test_case.sample for result in run.results] == [True]
