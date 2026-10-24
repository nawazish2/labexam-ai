"""The background worker: runs slow jobs outside the API, a few at a time. Today that is
grading; viva questions, transcription and the AI-code detector will join it. It also hands in
the code of students whose time is up (app.exams.submit_overdue).

    python -m app.worker

Run exactly one worker: at start-up it puts back any job the last one left half done, which is
how an exam carries on after the laptop restarts.
"""

import logging
import signal
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass
from functools import partial

from sqlalchemy.orm import Session, sessionmaker

from app import exams, grading, jobs
from app.db import SessionLocal
from app.models import JobKind
from app.sandbox import SandboxClient, SandboxError

THREADS = 4
POLL_SECONDS = 0.5
# How often to look for students past their deadline
SWEEP_SECONDS = 5

log = logging.getLogger("worker")


@dataclass(frozen=True)
class Task:
    run: Callable[[Session, int], None]
    # Called once when the job has failed for good, to mark its subject as failed
    gave_up: Callable[[Session, int, str], None]


def tasks(sandbox: SandboxClient) -> dict[JobKind, Task]:
    return {JobKind.grade: Task(partial(grading.grade, sandbox=sandbox), grading.gave_up)}


def run_next(session_factory: sessionmaker[Session], handlers: dict[JobKind, Task]) -> bool:
    """Runs the next due job, if any. Returns False when the queue is empty."""
    with session_factory() as db:
        job = jobs.claim(db)
        if job is None:
            return False
        task = handlers[job.kind]
        started = time.monotonic()
        try:
            task.run(db, job.subject_id)
        except SandboxError as error:
            # The sandbox restarting or overloaded: worth another try in a few seconds
            db.rollback()
            reason = f"The code sandbox failed: {error}"
            if jobs.fail(db, job, reason, retry=True):
                log.warning("job %s (%s): %s; trying again soon", job.id, job.kind, reason)
            else:
                log.error("job %s (%s): %s; giving up", job.id, job.kind, reason)
                task.gave_up(db, job.subject_id, reason)
        except Exception as error:
            db.rollback()
            log.exception("job %s (%s) failed", job.id, job.kind)
            jobs.fail(db, job, repr(error), retry=False)
            task.gave_up(db, job.subject_id, "Something went wrong while grading.")
        else:
            jobs.finish(db, job)
            log.info("job %s (%s) done in %.1f s", job.id, job.kind, time.monotonic() - started)
    return True


def loop(handlers: dict[JobKind, Task], stop: threading.Event) -> None:
    while not stop.is_set():
        try:
            if not run_next(SessionLocal, handlers):
                stop.wait(POLL_SECONDS)
        except Exception:
            # The database going away for a moment must not end the thread
            log.exception("worker loop error")
            stop.wait(5)


def sweep(stop: threading.Event) -> None:
    while not stop.is_set():
        try:
            with SessionLocal() as db:
                handed_in = exams.submit_overdue(db)
            if handed_in:
                log.info("handed in %d answer(s) at the deadline", handed_in)
        except Exception:
            log.exception("deadline sweep error")
        stop.wait(SWEEP_SECONDS)


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    logging.getLogger("httpx").setLevel(logging.WARNING)  # one line per sandbox call otherwise
    with SessionLocal() as db:
        recovered = jobs.recover(db)
    if recovered:
        log.info("put %d unfinished job(s) back in the queue", recovered)
    handlers = tasks(SandboxClient())
    stop = threading.Event()
    # As the container's main process, Python would otherwise ignore `docker compose stop`
    signal.signal(signal.SIGTERM, lambda *_: stop.set())
    signal.signal(signal.SIGINT, lambda *_: stop.set())
    threads = [
        threading.Thread(target=loop, args=(handlers, stop), name=f"worker-{n}")
        for n in range(THREADS)
    ]
    threads.append(threading.Thread(target=sweep, args=(stop,), name="deadlines"))
    for thread in threads:
        thread.start()
    log.info("worker started with %d threads", THREADS)
    stop.wait()
    log.info("stopping after the jobs in progress")
    for thread in threads:
        thread.join(timeout=8)


if __name__ == "__main__":
    main()
