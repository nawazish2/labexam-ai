"""Exams: which version of each question every seat gets, the exam clock, and handing in.

An exam has one to four questions, like a real practical paper. Each question has its own
pool of versions and its own random offset, so for every question the students around a
seat get versions different from that seat's.

The server's clock is the only one that counts. Starting an exam gives every seated student
the same deadline, which the teacher can extend for everyone or for one student. Code saved
after a student's deadline is refused, and the worker hands in each student's last autosave
once the deadline has passed (see submit_overdue).
"""

import random
import re
from datetime import UTC, datetime, timedelta
from string import ascii_uppercase
from typing import Literal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app import grading, jobs, viva
from app.models import (
    Answer,
    CodeSnapshot,
    Exam,
    ExamQuestion,
    ExamSession,
    JobKind,
    Problem,
    SessionState,
    SubmissionKind,
    Variant,
    utcnow,
)

# The most questions an exam can have
MAX_QUESTIONS = 4

# Room for the last autosave, sent just before the deadline, to arrive
GRACE = timedelta(seconds=15)
# What the exam page reports. Each is only a hint for the teacher and never changes marks.
EventKind = Literal[
    "focus_lost", "focus_back", "paste", "fullscreen_exit", "fullscreen_enter", "offline", "online"
]
# A student can still save and hand in code in these states
OPEN = (SessionState.not_started, SessionState.coding)

_SEAT = re.compile(r"^\s*([A-Za-z])\s*(\d{1,2})\s*$")


def as_utc(moment: datetime) -> datetime:
    """SQLite, which the tests use, gives times back without a time zone; they are UTC."""
    return moment if moment.tzinfo else moment.replace(tzinfo=UTC)


def seat_label(row: int, col: int) -> str:
    """Rows are lettered from A at the front and seats numbered from 1: row 2, seat 3 is C4."""
    return f"{ascii_uppercase[row]}{col + 1}"


def parse_seat(label: str) -> tuple[int, int] | None:
    match = _SEAT.match(label)
    if match is None:
        return None
    return ascii_uppercase.index(match[1].upper()), int(match[2]) - 1


def variant_step(pool_size: int) -> int:
    """How many variants on the next row is from the seat in front. The seat to the right is
    always one on, so a step of 3 keeps all eight neighbours apart once there are 5 or more
    variants, and 2 does it with exactly 4. Three can't (any 2 by 2 block of seats needs
    four), so with 2 or 3 variants only the left, right, front and back neighbours differ."""
    if pool_size >= 5:
        return 3
    if pool_size == 4:
        return 2
    return 1


def variant_for_seat(row: int, col: int, pool: list[Variant], offset: int) -> Variant:
    return pool[(variant_step(len(pool)) * row + col + offset) % len(pool)]


def new_offset() -> int:
    """So the same seat doesn't get the same variant in every exam."""
    return random.randrange(10_000)


def variant_pool(db: Session, problem: Problem) -> list[Variant]:
    """The variants students can get: those the teacher approved whose solution passes all of
    their own tests."""
    checks = grading.solution_checks(db, [variant.id for variant in problem.variants])
    return [
        variant
        for variant in problem.variants
        if variant.approved
        and variant.id in checks
        and grading.check_state(checks[variant.id]) == "passed"
    ]


def is_sql(problem: Problem) -> bool:
    return problem.original.solution_language == "sql"


def languages_for(question: ExamQuestion) -> list[str]:
    """What a question may be answered in: SQL for an SQL question, else the exam's others."""
    if is_sql(question.problem):
        return ["sql"]
    return [language for language in question.exam.languages if language != "sql"]


def answers_for_seat(
    session: ExamSession, questions: list[ExamQuestion], pools: list[list[Variant]]
) -> list[Answer]:
    """A fresh answer to every question, each on the version this seat gets."""
    return [
        Answer(
            question=question,
            variant=variant_for_seat(
                session.seat_row, session.seat_col, pool, question.variant_offset
            ),
        )
        for question, pool in zip(questions, pools, strict=True)
    ]


def assign_variants(exam: Exam, pools: list[list[Variant]]) -> None:
    """Gives every seated student a new answer sheet for the exam's questions."""
    for session in exam.sessions:
        session.answers = answers_for_seat(session, exam.questions, pools)


def status(exam: Exam, now: datetime) -> Literal["draft", "live", "ended"]:
    """Live until the last student who can still code runs out of time."""
    if exam.started_at is None or exam.ends_at is None:
        return "draft"
    deadlines = [
        as_utc(session.deadline)
        for session in exam.sessions
        if session.state in OPEN and session.deadline is not None
    ]
    return "live" if now < max([as_utc(exam.ends_at), *deadlines]) else "ended"


def start(exam: Exam, now: datetime) -> None:
    exam.started_at = now
    exam.ends_at = now + timedelta(minutes=exam.duration_minutes)
    for session in exam.sessions:
        session.deadline = exam.ends_at


def end_now(exam: Exam, now: datetime) -> None:
    """Ends the exam for everyone, extra time included."""
    exam.ends_at = now
    for session in exam.sessions:
        if session.state in OPEN:
            session.deadline = now


def extend(sessions: list[ExamSession], minutes: int, now: datetime) -> None:
    """Extra time counts from now when the deadline has already passed, so a student who
    arrives late, or whose laptop died near the end, really gets the minutes."""
    for session in sessions:
        if session.state in OPEN and session.deadline is not None:
            session.deadline = max(as_utc(session.deadline), now) + timedelta(minutes=minutes)


def still_open(session: ExamSession, now: datetime) -> bool:
    """Whether the student may still save or hand in code."""
    return (
        session.state in OPEN
        and session.deadline is not None
        and now <= as_utc(session.deadline) + GRACE
    )


def save_code(db: Session, answer: Answer, language: str, code: str, now: datetime) -> None:
    """An autosave of one answer. Each change is kept as a snapshot for the teacher's review."""
    if (language, code) != (answer.language, answer.code):
        answer.language, answer.code = language, code
        db.add(CodeSnapshot(answer_id=answer.id, language=language, code=code, saved_at=now))
    answer.saved_at = now
    answer.session.saved_at = now


def hand_in(db: Session, session: ExamSession, now: datetime, *, auto: bool = False) -> None:
    """Hands in every answer's saved code and queues each for grading on its hidden tests.
    An answer with no code is handed in as no answer."""
    for answer in session.answers:
        if answer.language and answer.code and answer.code.strip():
            answer.submission = grading.submit(
                db,
                answer.variant,
                session.student,
                SubmissionKind.answer,
                answer.language,
                answer.code,
            )
            # A hint for the teacher, scored if the AI-code detector is installed
            # (app/detector.py)
            jobs.enqueue(db, JobKind.detect, answer.submission.id)
    session.state = SessionState.submitted
    session.submitted_at = now
    session.auto_submitted = auto
    viva.after_hand_in(db, session)


def submit_overdue(db: Session, now: datetime | None = None) -> int:
    """Hands in the last autosave of every student still coding past their deadline. The
    worker runs this every few seconds; returns how many it handed in."""
    now = now or utcnow()
    sessions = db.scalars(
        select(ExamSession)
        .where(ExamSession.state == SessionState.coding, ExamSession.deadline < now - GRACE)
        .with_for_update(skip_locked=True)
    ).all()
    for session in sessions:
        hand_in(db, session, now, auto=True)
    db.commit()
    return len(sessions)
