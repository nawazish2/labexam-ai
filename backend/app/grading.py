"""Grade a submission: compile once, run every test, store the marks.
Marks come from the tests only."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import SessionLocal
from app.models import Job, JobStatus, JudgeResult, Problem, Submission, TestCase
from app.sandbox import SandboxClient, SandboxError


def same_output(got: str, want: str) -> bool:
    def lines(text: str) -> list[str]:
        return [line.rstrip() for line in text.rstrip().splitlines()]

    return lines(got) == lines(want)


def marks(passed: int, total: int) -> int:
    return round(100 * passed / total) if total else 0


def grade(db: Session, sandbox: SandboxClient, job_id: int) -> None:
    job = db.get(Job, job_id)
    submission = db.get(Submission, job.ref_id)
    problem = db.get(Problem, submission.problem_id)
    tests = db.scalars(
        select(TestCase).where(TestCase.problem_id == problem.id).order_by(TestCase.position)
    ).all()

    for attempt in (1, 2):
        job.status = JobStatus.running
        db.commit()
        try:
            runs = sandbox.run_tests(
                submission.language,
                submission.source,
                [test.stdin for test in tests],
                time_limit_ms=problem.time_limit_ms,
                memory_limit_mb=problem.memory_limit_mb,
            )
            break
        except SandboxError as exc:
            # The sandbox broke, not the student's code: retry once, then ask the teacher
            job.error = str(exc)
            job.status = JobStatus.pending if attempt == 1 else JobStatus.failed
            db.commit()
            if attempt == 2:
                return

    passed = 0
    for test, run in zip(tests, runs, strict=True):
        ok = run.ok and same_output(run.stdout, test.expected_stdout)
        passed += ok
        db.add(
            JudgeResult(
                submission_id=submission.id,
                test_case_id=test.id,
                status=run.status,
                time_ms=run.time_ms,
                memory_kb=run.memory_kb,
                stdout=run.stdout,
                passed=ok,
            )
        )
    submission.tests_passed = passed
    submission.tests_total = len(tests)
    submission.marks = marks(passed, len(tests))
    if runs and runs[0].status == "Compile Error":
        submission.compile_error = runs[0].stderr
    job.error = None
    job.status = JobStatus.done
    db.commit()


def resume_unfinished(db: Session, sandbox: SandboxClient) -> None:
    """Grade jobs that an API restart cut off. A `running` job has no grader any more, so it
    goes back to `pending` first."""
    jobs = db.scalars(
        select(Job).where(
            Job.kind == "grade", Job.status.in_([JobStatus.pending, JobStatus.running])
        )
    ).all()
    for job in jobs:
        job.status = JobStatus.pending
    db.commit()
    for job in jobs:
        grade(db, sandbox, job.id)


def resume_grade_jobs() -> None:
    with SessionLocal() as db:
        resume_unfinished(db, SandboxClient())


def run_grade_job(job_id: int) -> None:
    """The background task: its own database session, because the request's session is closed."""
    with SessionLocal() as db:
        grade(db, SandboxClient(), job_id)
