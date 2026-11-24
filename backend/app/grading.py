"""Grading: compile a submission once in the sandbox, run it on every test of its variant and
store how it did on each. Marks are the share of hidden tests passed, out of 10; sample tests
are run too, so students and teachers can see them, but never count. A student's practice run
(SubmissionKind.sample_run) runs the sample tests only.

Run `python -m app.grading` while the worker is running to check grading end to end.
"""

import math
import sys
import time
import uuid
from collections.abc import Iterable
from typing import Literal

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app import jobs
from app.db import SessionLocal
from app.models import (
    Job,
    JobKind,
    JudgeResult,
    Problem,
    Role,
    Submission,
    SubmissionKind,
    SubmissionStatus,
    TestCase,
    User,
    Variant,
    Verdict,
    utcnow,
)
from app.sandbox import HELLO, RunResult, SandboxClient, SandboxError

# How much of each program's output is kept for the review page
OUTPUT_KEPT = 4000
COMPILE_OUTPUT_KEPT = 8000

VERDICTS = {
    "Time Limit Exceeded": Verdict.time_limit,
    "Memory Limit Exceeded": Verdict.memory_limit,
    "Output Limit Exceeded": Verdict.output_limit,
}


# How a program's output is compared with the expected one, per problem
Checker = Literal["exact", "close", "at_least"]


def number(token: str) -> float | None:
    try:
        value = float(token)
    except ValueError:
        return None
    return value if math.isfinite(value) else None


def same_token(got: str, want: str, checker: Checker, tolerance: float) -> bool:
    expected = number(want)
    actual = number(got)
    if expected is None or actual is None:
        return got == want  # words are always compared exactly
    # Room for float rounding only, so a tolerance of 0.01 takes 0.96 for 0.97: a few units
    # in the last place of the numbers compared, never more than the values can show
    slack = tolerance + 4 * math.ulp(max(abs(actual), abs(expected), tolerance))
    if checker == "close":
        return abs(actual - expected) <= slack
    return actual >= expected - slack


def same_output(
    actual: str, expected: str, checker: Checker = "exact", tolerance: float = 0
) -> bool:
    """The same words and numbers in the same order. Spaces, tabs, line breaks and blank lines
    don't matter, so nobody loses marks over formatting. With the "close" checker each number
    may be off by the tolerance either way (an ML model's loss, say); with "at_least" it may be
    any higher, or lower by the tolerance (a model's accuracy)."""
    got, want = actual.split(), expected.split()
    if checker == "exact":
        return got == want
    return len(got) == len(want) and all(
        same_token(a, b, checker, tolerance) for a, b in zip(got, want, strict=True)
    )


def verdict(
    run: RunResult, expected_output: str, checker: Checker = "exact", tolerance: float = 0
) -> Verdict:
    if run.ok:
        passed = same_output(run.stdout, expected_output, checker, tolerance)
        return Verdict.passed if passed else Verdict.wrong_answer
    # Anything else (a crash, a non-zero exit, a signal) is the program's own error
    return VERDICTS.get(run.status, Verdict.runtime_error)


def submit(
    db: Session,
    variant: Variant,
    user: User | None,
    kind: SubmissionKind,
    language: str,
    source: str,
    *,
    queue: bool = True,
) -> Submission:
    """Saves a submission and queues it for grading when the caller commits. `user` is None
    for checks the system runs by itself. With `queue=False` nothing is queued: the caller
    grades it straight away, and the worker must not grade it at the same time."""
    submission = Submission(
        variant=variant,
        user_id=user.id if user else None,
        kind=kind,
        language=language,
        source=source,
    )
    db.add(submission)
    db.flush()
    if queue:
        jobs.enqueue(db, JobKind.grade, submission.id)
    return submission


def grade(db: Session, submission_id: int, sandbox: SandboxClient) -> None:
    """The worker's grading job. A SandboxError is left to the worker, which tries again."""
    submission = db.get(Submission, submission_id)
    if submission is None:
        return  # deleted with its problem while it waited in the queue
    submission.status = SubmissionStatus.grading
    db.commit()

    variant = submission.variant
    # A student's practice run only touches the sample tests, which they can see anyway; it
    # counts those. Everything else runs every test and counts the hidden ones.
    practice = submission.kind == SubmissionKind.sample_run
    tests = [test for test in variant.tests if test.sample or not practice]
    problem = variant.problem
    try:
        batch = sandbox.run_tests(
            submission.language,
            submission.source,
            [test.input for test in tests],
            time_limit_ms=problem.time_limit_ms,
            memory_limit_mb=problem.memory_limit_mb,
            files=problem.data,
        )
    except SandboxError:
        submission.status = SubmissionStatus.queued  # back in line until the worker tries again
        db.commit()
        raise

    submission.results.clear()  # grading again replaces the old results
    submission.total = sum(test.sample == practice for test in tests)
    if batch.compile_error:
        compiler = batch.compile_error
        submission.status = SubmissionStatus.compile_error
        submission.compile_output = (compiler.stderr or compiler.stdout)[:COMPILE_OUTPUT_KEPT]
        submission.passed = 0
    else:
        for test, run in zip(tests, batch.runs, strict=True):
            submission.results.append(
                JudgeResult(
                    test_case=test,
                    verdict=verdict(run, test.expected_output, problem.checker, problem.tolerance),
                    time_ms=run.time_ms,
                    memory_kb=run.memory_kb,
                    output=run.stdout[:OUTPUT_KEPT],
                    stderr=run.stderr[:OUTPUT_KEPT],
                )
            )
        submission.status = SubmissionStatus.graded
        submission.compile_output = None
        submission.passed = sum(
            result.verdict == Verdict.passed and result.test_case.sample == practice
            for result in submission.results
        )
    submission.error = None
    submission.graded_at = utcnow()
    db.commit()


def solution_checks(db: Session, variant_ids: Iterable[int]) -> dict[int, Submission]:
    """The latest run of each variant's own solution against its tests, by variant id."""
    checks = db.scalars(
        select(Submission)
        .where(
            Submission.variant_id.in_(list(variant_ids)),
            Submission.kind == SubmissionKind.solution_check,
        )
        .order_by(Submission.id.desc())
    ).all()
    latest: dict[int, Submission] = {}
    for check in checks:
        latest.setdefault(check.variant_id, check)
    return latest


def check_state(check: Submission) -> Literal["checking", "passed", "failed"]:
    """A variant's solution must pass every test, samples included, before students get it."""
    if check.status in (SubmissionStatus.queued, SubmissionStatus.grading):
        return "checking"
    if check.status == SubmissionStatus.graded and all(
        result.verdict == Verdict.passed for result in check.results
    ):
        return "passed"
    return "failed"


def gave_up(db: Session, submission_id: int, error: str) -> None:
    """Called when grading failed for good, so the submission shows it rather than waiting."""
    submission = db.get(Submission, submission_id)
    if submission is not None:
        submission.status = SubmissionStatus.failed
        submission.error = error
        db.commit()


# The end-to-end check: A + B in every language that reads numbers (SQL reads a database
# instead; `python -m app.sandbox` checks it), plus a wrong answer and a compile error
CHECKS = [
    *(
        (language, source, SubmissionStatus.graded, 2)
        for language, source in HELLO.items()
        if language != "sql"
    ),
    ("python", "a, b = map(int, input().split())\nprint(a - b)\n", SubmissionStatus.graded, 0),
    ("cpp", "int main() { return 0 }\n", SubmissionStatus.compile_error, 0),
]
CHECK_TIMEOUT_S = 90


def main() -> int:
    with SessionLocal() as db:
        teacher = User(
            name="Grading check",
            email=f"grading-check-{uuid.uuid4().hex[:8]}@example.com",
            role=Role.teacher,
            password_hash="!",  # no password works with this
        )
        variant = Variant(
            number=0,
            statement="Print the sum of two integers.",
            solution=HELLO["python"],
            solution_language="python",
            tests=[
                TestCase(position=0, input="2 3\n", expected_output="5\n", sample=True),
                TestCase(position=1, input="10 20\n", expected_output="30\n"),
                TestCase(position=2, input="-4 4\n", expected_output="0"),
            ],
        )
        problem = Problem(title="A + B (grading check)", variants=[variant])
        db.add_all([teacher, problem])
        db.flush()
        submissions = [
            submit(db, variant, teacher, SubmissionKind.teacher_run, language, source)
            for language, source, _, _ in CHECKS
        ]
        db.commit()
        ids = [submission.id for submission in submissions]
        try:
            print(f"Queued {len(submissions)} submissions; waiting for the worker...")
            deadline = time.monotonic() + CHECK_TIMEOUT_S
            while time.monotonic() < deadline:
                db.expire_all()
                waiting = db.scalars(
                    select(Submission.id).where(
                        Submission.id.in_(ids),
                        Submission.status.in_([SubmissionStatus.queued, SubmissionStatus.grading]),
                    )
                ).all()
                if not waiting:
                    break
                time.sleep(0.5)
            failed = False
            for submission, (language, _, status, passed) in zip(submissions, CHECKS, strict=True):
                ok = submission.status == status and submission.passed == passed
                failed |= not ok
                print(
                    f"{language:>6}: {'ok' if ok else 'FAILED'} "
                    f"({submission.status}, {submission.passed}/{submission.total} hidden tests)"
                )
            if any(s.status == SubmissionStatus.queued for s in submissions):
                print("Nothing was graded: is the worker running? (docker compose ps worker)")
            return 1 if failed else 0
        finally:
            db.rollback()
            db.execute(delete(Job).where(Job.kind == JobKind.grade, Job.subject_id.in_(ids)))
            db.delete(problem)
            db.delete(teacher)
            db.commit()


if __name__ == "__main__":
    sys.exit(main())
