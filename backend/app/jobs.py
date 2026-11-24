"""The job queue: rows in the jobs table that the worker (app/worker.py) takes one at a time.
A job is claimed with SELECT ... FOR UPDATE SKIP LOCKED, so two worker threads never take the
same job, and it stays in the table afterwards as a record of what ran."""

from collections.abc import Sequence
from datetime import timedelta

from sqlalchemy import case, select, update
from sqlalchemy.orm import Session

from app.models import Job, JobKind, JobStatus, utcnow


class JobFailed(Exception):
    """A job that can't succeed, for a reason worth showing as it is (no traceback, no retry)."""


class TryLater(Exception):
    """A job that must wait for another one to finish first; it doesn't count as an attempt."""


WAIT_DELAY = timedelta(seconds=3)


MAX_ATTEMPTS = 3
# Waits 10 s, then 20 s: long enough for the sandbox container to restart
RETRY_DELAY = timedelta(seconds=10)


def enqueue(db: Session, kind: JobKind, subject_id: int) -> Job:
    """Adds a job to the session; it is queued when the caller commits."""
    job = Job(kind=kind, subject_id=subject_id)
    db.add(job)
    return job


def claim(db: Session, kinds: Sequence[JobKind]) -> Job | None:
    """Takes a due job of one of these kinds and marks it running, or returns None. Kinds
    listed first go first; within a kind, the oldest job does."""
    priority = case({kind: rank for rank, kind in enumerate(kinds)}, value=Job.kind)
    job = db.scalar(
        select(Job)
        .where(Job.status == JobStatus.pending, Job.run_after <= utcnow(), Job.kind.in_(kinds))
        .order_by(priority, Job.id)
        .limit(1)
        .with_for_update(skip_locked=True)
    )
    if job is None:
        db.rollback()
        return None
    job.status = JobStatus.running
    job.attempts += 1
    job.started_at = utcnow()
    db.commit()
    return job


def finish(db: Session, job: Job) -> None:
    job.status = JobStatus.done
    job.error = None
    job.finished_at = utcnow()
    db.commit()


def fail(db: Session, job: Job, error: str, *, retry: bool) -> bool:
    """Records a failed attempt. Returns True if the job will be tried again later."""
    job.error = error
    if retry and job.attempts < MAX_ATTEMPTS:
        job.status = JobStatus.pending
        job.run_after = utcnow() + RETRY_DELAY * job.attempts
        db.commit()
        return True
    job.status = JobStatus.failed
    job.finished_at = utcnow()
    db.commit()
    return False


def postpone(db: Session, job: Job, error: str | None = None) -> None:
    """Puts the job back for a few seconds without counting the attempt."""
    job.status = JobStatus.pending
    job.attempts -= 1
    job.run_after = utcnow() + WAIT_DELAY
    job.error = error
    db.commit()


def recover(db: Session) -> int:
    """Puts jobs that were running when the worker stopped back in the queue. Only safe while
    no other worker is running, so call it once at start-up."""
    result = db.execute(
        update(Job)
        .where(Job.status == JobStatus.running)
        # The interrupted try doesn't count: the job did nothing wrong
        .values(
            status=JobStatus.pending,
            attempts=case((Job.attempts > 0, Job.attempts - 1), else_=0),
        )
    )
    db.commit()
    return result.rowcount
