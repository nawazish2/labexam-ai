from datetime import UTC, timedelta

import pytest
from sqlalchemy import delete, select
from sqlalchemy.orm import sessionmaker

from app import jobs, worker
from app.grading import submit
from app.llm import LLMError
from app.models import Job, JobKind, JobStatus, SubmissionKind, SubmissionStatus, utcnow
from app.sandbox import SandboxDown, SandboxError
from tests.fakes import FakeLLM, FakeSandbox, variant_answer

KINDS = list(JobKind)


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

    assert jobs.claim(sqlite_db, KINDS) is first
    assert jobs.claim(sqlite_db, KINDS) is second
    assert jobs.claim(sqlite_db, KINDS) is None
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


def test_a_stopped_sandbox_is_waited_for_without_using_attempts(sessions, sqlite_db, queued):
    down = worker.tasks(FakeSandbox(error=SandboxDown("connection refused")))

    for _ in range(jobs.MAX_ATTEMPTS + 2):
        worker.run_next(sessions, down)
        job = job_for(sqlite_db, queued)
        assert (job.status, job.attempts) == (JobStatus.pending, 0)
        assert job.error == "Waiting for the code sandbox: connection refused"
        assert queued.status == SubmissionStatus.queued
        job.run_after = utcnow()
        sqlite_db.commit()

    worker.run_next(sessions, worker.tasks(FakeSandbox()))
    job = job_for(sqlite_db, queued)
    assert (job.status, job.attempts, job.error) == (JobStatus.done, 1, None)
    assert queued.status == SubmissionStatus.graded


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
        jobs.claim(sqlite_db, KINDS)
        before = utcnow()
        retried = jobs.fail(sqlite_db, job, "busy", retry=True)
        delays.append(round((job.run_after - before).total_seconds()) if retried else None)

    assert delays == [10, 20, None]
    assert job.status == JobStatus.failed


def test_jobs_left_running_by_a_restart_go_back_in_the_queue(sqlite_db):
    for subject in (1, 2):
        jobs.enqueue(sqlite_db, JobKind.grade, subject)
    sqlite_db.commit()
    jobs.claim(sqlite_db, KINDS)

    assert jobs.recover(sqlite_db) == 1
    sqlite_db.expire_all()
    assert [job.status for job in sqlite_db.scalars(select(Job))] == [JobStatus.pending] * 2
    # The try the restart cut short isn't held against the job
    assert [job.attempts for job in sqlite_db.scalars(select(Job))] == [0, 0]


def test_recover_never_produces_negative_attempts(sqlite_db):
    job = jobs.enqueue(sqlite_db, JobKind.grade, 1)
    job.status = JobStatus.running
    job.attempts = 0
    sqlite_db.commit()

    assert jobs.recover(sqlite_db) == 1
    sqlite_db.refresh(job)
    assert (job.status, job.attempts) == (JobStatus.pending, 0)


def test_each_lane_takes_only_its_own_jobs(sqlite_db):
    variant_job = jobs.enqueue(sqlite_db, JobKind.generate_variant, 1)
    grade_job = jobs.enqueue(sqlite_db, JobKind.grade, 1)
    sqlite_db.commit()
    grading_kinds, _ = worker.LANES["grading"]
    ai_kinds, _ = worker.LANES["ai"]

    assert jobs.claim(sqlite_db, grading_kinds) is grade_job
    assert jobs.claim(sqlite_db, grading_kinds) is None
    assert jobs.claim(sqlite_db, ai_kinds) is variant_job
    # Every kind of job has a lane
    assert set().union(*(kinds for kinds, _ in worker.LANES.values())) == set(JobKind)


def generation_job(db, variant) -> Job:
    job = jobs.enqueue(db, JobKind.generate_variant, variant.problem_id)
    db.commit()
    return job


def test_the_ai_lane_makes_a_variant(sessions, sqlite_db, variant):
    job = generation_job(sqlite_db, variant)
    handlers = worker.lane(
        worker.tasks(FakeSandbox(), FakeLLM(variant_answer())), {JobKind.generate_variant}
    )

    assert worker.run_next(sessions, handlers) is True

    sqlite_db.expire_all()
    assert sqlite_db.get(Job, job.id).status == JobStatus.done
    assert [v.number for v in variant.problem.variants] == [0, 1]


def test_a_model_failure_is_tried_again(sessions, sqlite_db, variant):
    job = generation_job(sqlite_db, variant)
    handlers = worker.tasks(FakeSandbox(), FakeLLM(LLMError("can't reach Ollama")))

    worker.run_next(sessions, handlers)

    sqlite_db.expire_all()
    job = sqlite_db.get(Job, job.id)
    assert (job.status, job.error) == (
        JobStatus.pending,
        "The language model failed: can't reach Ollama",
    )


def test_no_usable_variant_fails_the_job_with_the_reason(sessions, sqlite_db, variant):
    job = generation_job(sqlite_db, variant)
    handlers = worker.tasks(FakeSandbox(), FakeLLM(*["nonsense"] * 3))

    worker.run_next(sessions, handlers)

    sqlite_db.expire_all()
    job = sqlite_db.get(Job, job.id)
    assert (job.status, job.attempts) == (JobStatus.failed, 1)
    assert job.error == (
        "No usable variant after 3 tries. The last was rejected: the answer wasn't a JSON object."
    )


def deleting_task(fail: bool) -> worker.Task:
    """A job whose exam is deleted while it runs: the task removes its own job row."""

    def run(db, subject_id):
        db.execute(delete(Job).where(Job.subject_id == subject_id))
        db.commit()
        if fail:
            raise RuntimeError("its answer is gone")

    def gave_up(db, subject_id, error):
        raise AssertionError("nothing should be marked for a deleted job")

    return worker.Task(run, gave_up, "bug")


@pytest.mark.parametrize("fail", [False, True])
def test_a_job_deleted_while_it_runs_is_dropped_quietly(sessions, sqlite_db, queued, caplog, fail):
    handlers = {JobKind.grade: deleting_task(fail)}

    assert worker.run_next(sessions, handlers) is True

    assert job_for(sqlite_db, queued) is None
    assert not [r for r in caplog.records if r.levelname in ("ERROR", "WARNING")]
    assert worker.run_next(sessions, handlers) is False
