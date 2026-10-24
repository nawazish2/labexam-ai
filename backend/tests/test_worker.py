from datetime import UTC, timedelta

import pytest
from sqlalchemy import select
from sqlalchemy.orm import sessionmaker

from app import jobs, worker
from app.grading import submit
from app.models import Job, JobKind, JobStatus, SubmissionKind, SubmissionStatus, utcnow
from app.sandbox import SandboxError
from tests.fakes import FakeSandbox


@pytest.fixture
def sessions(engine):
    """What the worker opens a session from; the same in-memory database as sqlite_db."""
    return sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


@pytest.fixture
def queued(sqlite_db, variant, teacher):
    submission = submit(sqlite_db, variant, teacher, SubmissionKind.teacher_run, "python", "")
    sqlite_db.commit()
    return submission


def job_for(db, submission) -> Job:
    db.expire_all()
    return db.scalar(select(Job).where(Job.subject_id == submission.id))


def test_an_empty_queue_has_nothing_to_run(sessions, engine):
    assert worker.run_next(sessions, worker.tasks(FakeSandbox())) is False


def test_the_worker_grades_a_queued_submission(sessions, sqlite_db, queued):
    assert worker.run_next(sessions, worker.tasks(FakeSandbox())) is True

    job = job_for(sqlite_db, queued)
    assert (job.status, job.attempts, job.error) == (JobStatus.done, 1, None)
    assert job.started_at is not None and job.finished_at is not None
    assert (queued.status, queued.passed, queued.total) == (SubmissionStatus.graded, 2, 2)
    assert worker.run_next(sessions, worker.tasks(FakeSandbox())) is False


def test_jobs_run_oldest_first_and_not_before_they_are_due(sqlite_db):
    later = jobs.enqueue(sqlite_db, JobKind.grade, 1)
    later.run_after = utcnow() + timedelta(minutes=1)
    first = jobs.enqueue(sqlite_db, JobKind.grade, 2)
    second = jobs.enqueue(sqlite_db, JobKind.grade, 3)
    sqlite_db.commit()

    assert jobs.claim(sqlite_db) is first
    assert jobs.claim(sqlite_db) is second
    assert jobs.claim(sqlite_db) is None
    assert later.status == JobStatus.pending


def test_a_sandbox_failure_is_tried_again_then_given_up(sessions, sqlite_db, queued):
    handlers = worker.tasks(FakeSandbox(error=SandboxError("go-judge is down")))

    worker.run_next(sessions, handlers)

    job = job_for(sqlite_db, queued)
    assert (job.status, job.attempts) == (JobStatus.pending, 1)
    # SQLite gives times back without a time zone; they are UTC
    assert job.run_after.replace(tzinfo=UTC) > utcnow() + timedelta(seconds=5)
    assert queued.status == SubmissionStatus.queued
    # Not due yet, so nothing runs
    assert worker.run_next(sessions, handlers) is False

    for _ in range(jobs.MAX_ATTEMPTS - 1):
        job.run_after = utcnow()
        sqlite_db.commit()
        worker.run_next(sessions, handlers)
        job = job_for(sqlite_db, queued)

    assert (job.status, job.attempts) == (JobStatus.failed, jobs.MAX_ATTEMPTS)
    assert job.error == "The code sandbox failed: go-judge is down"
    assert queued.status == SubmissionStatus.failed
    assert queued.error == "The code sandbox failed: go-judge is down"


def test_a_bug_fails_the_job_at_once(sessions, sqlite_db, queued):
    handlers = worker.tasks(FakeSandbox(error=KeyError("oops")))

    worker.run_next(sessions, handlers)

    job = job_for(sqlite_db, queued)
    assert (job.status, job.attempts) == (JobStatus.failed, 1)
    assert "oops" in job.error
    assert queued.status == SubmissionStatus.failed
    assert queued.error == "Something went wrong while grading."


def test_retries_wait_longer_each_time(sqlite_db):
    job = jobs.enqueue(sqlite_db, JobKind.grade, 1)
    sqlite_db.commit()

    delays = []
    for _ in range(jobs.MAX_ATTEMPTS):
        job.run_after = utcnow()
        sqlite_db.commit()
        jobs.claim(sqlite_db)
        before = utcnow()
        retried = jobs.fail(sqlite_db, job, "busy", retry=True)
        delays.append(round((job.run_after - before).total_seconds()) if retried else None)

    assert delays == [10, 20, None]
    assert job.status == JobStatus.failed


def test_jobs_left_running_by_a_restart_go_back_in_the_queue(sqlite_db):
    for subject in (1, 2):
        jobs.enqueue(sqlite_db, JobKind.grade, subject)
    sqlite_db.commit()
    jobs.claim(sqlite_db)

    assert jobs.recover(sqlite_db) == 1
    sqlite_db.expire_all()
    assert [job.status for job in sqlite_db.scalars(select(Job))] == [JobStatus.pending] * 2
