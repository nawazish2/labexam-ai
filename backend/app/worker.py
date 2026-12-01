"""The background worker: runs slow jobs outside the API, a few at a time. Jobs run in lanes:
three threads grade, and one thread does the work that needs the language model (viva
questions and scores first, then variants), because Ollama on a laptop answers one request at a
time and a long generation must never hold up grading. Transcription, the copy check and the
AI-code detector have a thread each. It also hands in the code of students whose time is up
(app.exams.submit_overdue), and queues the copy check of each exam once everyone has handed in
(app.copycheck.queue_finished).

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

from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from app import copycheck, detector, exams, grading, jobs, speech, variants, viva
from app.db import SessionLocal
from app.llm import LLMClient, LLMError
from app.models import Job, JobKind
from app.sandbox import SandboxClient, SandboxDown, SandboxError

# Job kinds each lane takes, most urgent first, and its number of threads. Students waiting
# for viva questions come before anything a teacher queued days ahead.
LANES = {
    "grading": ((JobKind.grade,), 3),
    "ai": ((JobKind.viva_questions, JobKind.score_viva, JobKind.generate_variant), 1),
    # Whisper on the CPU, apart from the model so a spoken answer never waits behind it
    "speech": ((JobKind.transcribe,), 1),
    # JPlag, a Java program that wants a few hundred MB for a moment after each exam
    "copy": ((JobKind.copy_check,), 1),
    # The AI-code detector, a small classifier on the CPU
    "detector": ((JobKind.detect,), 1),
}
POLL_SECONDS = 0.5
# How often to look for students past their deadline
SWEEP_SECONDS = 5
# Looks for stray recordings every this many sweeps (a minute)
STRAY_ROUNDS = 12

log = logging.getLogger("worker")


@dataclass(frozen=True)
class Task:
    run: Callable[[Session, int], None]
    # Called once when the job has failed for good, to mark its subject as failed
    gave_up: Callable[[Session, int, str], None]
    # Shown on the subject when a bug ends the job
    bug: str


def nothing_to_mark(db: Session, subject_id: int, error: str) -> None:
    """For jobs whose failure shows on the job itself (see the problem's generation view)."""


def tasks(
    sandbox: SandboxClient,
    llm: LLMClient | None = None,
    transcriber: speech.Transcriber | None = None,
    scorer: Callable[[], detector.Scorer | None] = detector.current,
) -> dict[JobKind, Task]:
    llm = llm or LLMClient()
    return {
        JobKind.grade: Task(
            partial(grading.grade, sandbox=sandbox),
            grading.gave_up,
            "Something went wrong while grading.",
        ),
        JobKind.generate_variant: Task(
            partial(variants.generate, sandbox=sandbox, llm=llm),
            nothing_to_mark,
            "Something went wrong while making a variant.",
        ),
        JobKind.viva_questions: Task(
            partial(viva.write_questions, sandbox=sandbox, llm=llm),
            partial(viva.questions_gave_up, sandbox=sandbox),
            "Something went wrong while writing the viva questions.",
        ),
        JobKind.score_viva: Task(
            partial(viva.score, llm=llm),
            viva.scoring_gave_up,
            "Something went wrong while scoring the viva.",
        ),
        JobKind.transcribe: Task(
            partial(speech.transcribe, transcriber=transcriber or speech.Whisper()),
            speech.gave_up,
            "The recording couldn't be transcribed.",
        ),
        JobKind.copy_check: Task(
            copycheck.run, copycheck.gave_up, "Something went wrong while comparing the answers."
        ),
        # Without a score the page shows no hint, which is all a failure needs
        JobKind.detect: Task(
            lambda db, submission_id: detector.detect(db, submission_id, scorer()),
            nothing_to_mark,
            "Something went wrong while running the AI-code detector.",
        ),
    }


def lane(handlers: dict[JobKind, Task], kinds: tuple[JobKind, ...]) -> dict[JobKind, Task]:
    """The lane's tasks, in its order of priority."""
    return {kind: handlers[kind] for kind in kinds}


def run_next(session_factory: sessionmaker[Session], handlers: dict[JobKind, Task]) -> bool:
    """Runs the next due job, if any. Returns False when the queue is empty."""
    with session_factory() as db:
        job = jobs.claim(db, list(handlers))
        if job is None:
            return False
        task = handlers[job.kind]
        job_id, kind = job.id, job.kind
        started = time.monotonic()
        try:
            task.run(db, job.subject_id)
        except SandboxDown as error:
            # Stopped or restarting: the job waits for it, with nothing lost and no attempt used,
            # because a job that gave up here would need the teacher to start it again
            db.rollback()
            jobs.postpone(db, job, f"Waiting for the code sandbox: {error}")
            log.info("job %s (%s): waiting for the code sandbox", job.id, job.kind)
        except (SandboxError, LLMError) as error:
            # The sandbox or Ollama restarting or overloaded: worth another try in a few seconds
            db.rollback()
            service = "code sandbox" if isinstance(error, SandboxError) else "language model"
            reason = f"The {service} failed: {error}"
            if jobs.fail(db, job, reason, retry=True):
                log.warning("job %s (%s): %s; trying again soon", job.id, job.kind, reason)
            else:
                log.error("job %s (%s): %s; giving up", job.id, job.kind, reason)
                task.gave_up(db, job.subject_id, reason)
        except jobs.TryLater:
            db.rollback()
            jobs.postpone(db, job)
        except jobs.JobFailed as error:
            db.rollback()
            log.warning("job %s (%s) failed: %s", job.id, job.kind, error)
            jobs.fail(db, job, str(error), retry=False)
            if isinstance(error, speech.TranscriptionFailed):
                speech.gave_up(db, job.subject_id, str(error), audio_file=error.audio_file)
            else:
                task.gave_up(db, job.subject_id, str(error))
        except Exception as error:
            db.rollback()
            if deleted(db, job_id):
                # Its exam was deleted while it ran (a teacher, or a check cleaning up after
                # itself): there is nothing left to record, and nothing went wrong
                log.info("job %s (%s): deleted while it ran", job_id, kind)
                return True
            log.exception("job %s (%s) failed", job.id, job.kind)
            jobs.fail(db, job, repr(error), retry=False)
            task.gave_up(db, job.subject_id, task.bug)
        else:
            if deleted(db, job_id):
                log.info("job %s (%s): deleted while it ran", job_id, kind)
                return True
            jobs.finish(db, job)
            log.info("job %s (%s) done in %.1f s", job.id, job.kind, time.monotonic() - started)
    return True


def deleted(db: Session, job_id: int) -> bool:
    return db.scalar(select(Job.id).where(Job.id == job_id)) is None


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
    rounds = 0
    while not stop.is_set():
        try:
            with SessionLocal() as db:
                handed_in = exams.submit_overdue(db)
                vivas = viva.finish_overdue(db)
                checks = copycheck.queue_finished(db)
                # Recordings are deleted once transcribed; this catches any left behind
                strays = speech.clear_strays(db) if rounds % STRAY_ROUNDS == 0 else 0
            if handed_in:
                log.info("handed in %d answer(s) at the deadline", handed_in)
            if vivas:
                log.info("ended %d viva(s) whose time was up", vivas)
            if checks:
                log.info("queued the copy check of %d finished exam(s)", checks)
            if strays:
                log.info("deleted %d recording(s) nobody was waiting on", strays)
        except Exception:
            log.exception("deadline sweep error")
        rounds += 1
        stop.wait(SWEEP_SECONDS)


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    logging.getLogger("httpx").setLevel(logging.WARNING)  # one line per sandbox call otherwise
    with SessionLocal() as db:
        recovered = jobs.recover(db)
    if recovered:
        log.info("put %d unfinished job(s) back in the queue", recovered)
    handlers = tasks(SandboxClient(), LLMClient(), speech.Whisper())
    stop = threading.Event()
    # As the container's main process, Python would otherwise ignore `docker compose stop`
    signal.signal(signal.SIGTERM, lambda *_: stop.set())
    signal.signal(signal.SIGINT, lambda *_: stop.set())
    threads = [
        threading.Thread(target=loop, args=(lane(handlers, kinds), stop), name=f"{name}-{n}")
        for name, (kinds, count) in LANES.items()
        for n in range(count)
    ]
    threads.append(threading.Thread(target=sweep, args=(stop,), name="deadlines"))
    for thread in threads:
        thread.start()
    log.info("worker started: %s", ", ".join(f"{n} {name}" for name, (_, n) in LANES.items()))
    stop.wait()
    log.info("stopping after the jobs in progress")
    for thread in threads:
        thread.join(timeout=8)


if __name__ == "__main__":
    main()
