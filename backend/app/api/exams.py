"""Exams for the teacher: set one up on a problem, seat the students (each seat gets its own
variant), start it, give extra time, end it, and follow every student's progress."""

from collections import Counter
from datetime import datetime, timedelta
from typing import Literal

from fastapi import APIRouter, HTTPException, Response, status
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app import copycheck, exams, viva
from app.api.problems import Db, LanguageName, Title, get_problem
from app.auth import Teacher
from app.models import (
    CodeSnapshot,
    CopyCheck,
    CopyCheckStatus,
    Exam,
    ExamSession,
    IntegrityEvent,
    Problem,
    Role,
    SessionState,
    SimilarityPair,
    SubmissionStatus,
    User,
    Variant,
    utcnow,
)

router = APIRouter(prefix="/exams", tags=["exams"])


class ExamIn(BaseModel):
    title: Title
    problem_id: int
    duration_minutes: int = Field(ge=5, le=360)
    languages: list[LanguageName] = Field(min_length=1, max_length=5)
    rows: int = Field(6, ge=1, le=26)
    cols: int = Field(8, ge=1, le=20)
    # What the hidden tests and the viva are worth; 0 for the viva means no viva
    test_marks: int = Field(10, ge=1, le=100)
    viva_marks: int = Field(10, ge=0, le=100)

    @field_validator("languages")
    @classmethod
    def without_repeats(cls, languages: list[str]) -> list[str]:
        return list(dict.fromkeys(languages))


class SeatIn(BaseModel):
    roll_no: str = Field(min_length=1, max_length=20)
    seat: str | None = Field(
        None, max_length=10, description='Like "C4". Left out, the next free seat, row by row.'
    )


class SeatPlanIn(BaseModel):
    students: list[SeatIn] = Field(min_length=1, max_length=26 * 20)


class Minutes(BaseModel):
    minutes: int = Field(ge=1, le=180)


class AnswerOut(BaseModel):
    submission_id: int
    status: SubmissionStatus
    # Hidden tests only; marks are out of 10
    passed: int | None
    total: int | None
    marks: float | None


class MarksOut(BaseModel):
    """Marks so far; a part is empty until it can be worked out."""

    tests: float | None
    viva: float | None
    total: float | None
    out_of: int
    # Set once the teacher signs off
    final: float | None


class SessionOut(BaseModel):
    id: int
    student_id: int
    name: str
    roll_no: str | None
    seat: str
    row: int
    col: int
    variant_id: int
    variant_number: int
    state: SessionState
    deadline: datetime | None
    started_at: datetime | None
    saved_at: datetime | None
    submitted_at: datetime | None
    auto_submitted: bool
    answer: AnswerOut | None
    marks: MarksOut
    # Viva answers the model couldn't score, which the teacher must
    needs_review: int
    # Hints for the teacher; they never change marks
    focus_lost: int
    pastes: int
    # The AI-code detector's score for the answer, 0 to 1, and whether it reaches the model's
    # threshold; empty without an answer or a detector
    ai_score: float | None
    ai_flagged: bool | None
    # The closest copy-check match, 0 when no pair reaches 30 %; empty until the check has run
    # and for an answer it couldn't compare
    copy_match: float | None


class ExamOut(BaseModel):
    id: int
    title: str
    problem_id: int
    problem_title: str
    duration_minutes: int
    languages: list[str]
    rows: int
    cols: int
    test_marks: int
    viva_marks: int
    status: Literal["draft", "live", "ended"]
    created_at: datetime
    started_at: datetime | None
    ends_at: datetime | None
    # The server's clock, so the page can show time left without trusting the laptop's
    now: datetime
    sessions: list[SessionOut]


class ExamSummary(BaseModel):
    id: int
    title: str
    problem_title: str
    status: Literal["draft", "live", "ended"]
    students: int
    duration_minutes: int
    test_marks: int
    viva_marks: int
    created_at: datetime
    started_at: datetime | None
    ends_at: datetime | None
    # How many seats are in each state, so the list can tell marking from signed off
    states: dict[SessionState, int]
    # Students with viva answers the model couldn't score
    needs_review: int
    # Versions handed out across the seats
    variants: int
    # The class average of the signed-off marks
    average: float | None


class EventOut(BaseModel):
    kind: str
    chars: int | None
    detail: str | None
    happened_at: datetime
    received_at: datetime


class SnapshotOut(BaseModel):
    saved_at: datetime
    language: str
    length: int


class SessionDetail(SessionOut):
    language: str | None
    code: str | None
    events: list[EventOut]
    snapshots: list[SnapshotOut]


def hint_counts(db: Session, session_ids: list[int]) -> Counter[tuple[int, str]]:
    rows = db.execute(
        select(IntegrityEvent.session_id, IntegrityEvent.kind, func.count())
        .where(
            IntegrityEvent.session_id.in_(session_ids),
            IntegrityEvent.kind.in_(["focus_lost", "paste"]),
        )
        .group_by(IntegrityEvent.session_id, IntegrityEvent.kind)
    ).all()
    return Counter({(session_id, kind): count for session_id, kind, count in rows})


def marks_out(session: ExamSession) -> MarksOut:
    marks = viva.marks(session)
    return MarksOut(
        tests=marks.tests,
        viva=marks.viva,
        total=marks.total,
        out_of=marks.out_of,
        final=session.final_marks,
    )


def closest_matches(db: Session, exam: Exam) -> dict[int, float] | None:
    """Each student's closest copy-check match by session, or None until the check is done."""
    check = db.scalar(
        select(CopyCheck).where(
            CopyCheck.exam_id == exam.id, CopyCheck.status == CopyCheckStatus.done
        )
    )
    if check is None or not copycheck.ready(exam) or copycheck.stale(exam, check):
        return None
    # Only answers JPlag actually compared get a number; one it skipped, or the only answer in
    # its language, was never compared and stays empty rather than reading as "no match"
    by_language = Counter(session.submission.language for session in copycheck.answered(exam))
    skipped = {item["session_id"] for item in check.skipped}
    closest: dict[int, float] = {
        session.id: 0
        for session in copycheck.answered(exam)
        if by_language[session.submission.language] > 1 and session.id not in skipped
    }
    pairs = db.execute(
        select(SimilarityPair.first_id, SimilarityPair.second_id, SimilarityPair.similarity).where(
            SimilarityPair.check_id == check.id
        )
    )
    for first, second, similarity in pairs:
        for session_id in (first, second):
            closest[session_id] = max(closest.get(session_id, 0), similarity)
    return closest


def session_fields(
    session: ExamSession,
    hints: Counter[tuple[int, str]],
    closest: dict[int, float] | None,
) -> dict:
    answer = session.submission
    detection = answer.detection if answer else None
    return {
        "id": session.id,
        "student_id": session.student_id,
        "name": session.student.name,
        "roll_no": session.student.roll_no,
        "seat": exams.seat_label(session.seat_row, session.seat_col),
        "row": session.seat_row,
        "col": session.seat_col,
        "variant_id": session.variant_id,
        "variant_number": session.variant.number,
        "state": session.state,
        "deadline": session.deadline,
        "started_at": session.started_at,
        "saved_at": session.saved_at,
        "submitted_at": session.submitted_at,
        "auto_submitted": session.auto_submitted,
        "answer": AnswerOut(
            submission_id=answer.id,
            status=answer.status,
            passed=answer.passed,
            total=answer.total,
            marks=answer.marks,
        )
        if answer
        else None,
        "marks": marks_out(session),
        "needs_review": sum(question.needs_review for question in session.viva),
        "focus_lost": hints[(session.id, "focus_lost")],
        "pastes": hints[(session.id, "paste")],
        "ai_score": detection.score if detection else None,
        "ai_flagged": detection.flagged if detection else None,
        "copy_match": None if closest is None else closest.get(session.id),
    }


def exam_out(db: Session, exam: Exam) -> ExamOut:
    now = utcnow()
    hints = hint_counts(db, [session.id for session in exam.sessions])
    closest = closest_matches(db, exam)
    return ExamOut(
        id=exam.id,
        title=exam.title,
        problem_id=exam.problem_id,
        problem_title=exam.problem.title,
        duration_minutes=exam.duration_minutes,
        languages=exam.languages,
        rows=exam.rows,
        cols=exam.cols,
        test_marks=exam.test_marks,
        viva_marks=exam.viva_marks,
        status=exams.status(exam, now),
        created_at=exam.created_at,
        started_at=exam.started_at,
        ends_at=exam.ends_at,
        now=now,
        sessions=[
            SessionOut(**session_fields(session, hints, closest)) for session in exam.sessions
        ],
    )


def get_exam(db: Session, exam_id: int) -> Exam:
    exam = db.get(Exam, exam_id)
    if exam is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "There is no such exam.")
    return exam


def get_session(exam: Exam, session_id: int) -> ExamSession:
    for session in exam.sessions:
        if session.id == session_id:
            return session
    raise HTTPException(status.HTTP_404_NOT_FOUND, "That student isn't seated in this exam.")


def not_started(exam: Exam, action: str) -> None:
    if exam.started_at is not None:
        raise HTTPException(
            status.HTTP_409_CONFLICT, f"The exam has started, so you can't {action} any more."
        )


def refuse(message: str) -> HTTPException:
    return HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, message)


def pool_for(db: Session, problem: Problem) -> list[Variant]:
    pool = exams.variant_pool(db, problem)
    if not pool:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            "No approved version of this problem has passed its solution check yet, so "
            "there is nothing to give the students. Fix the problem's tests first.",
        )
    return pool


def check_grid(exam: Exam, rows: int, cols: int) -> None:
    for session in exam.sessions:
        if session.seat_row >= rows or session.seat_col >= cols:
            seat = exams.seat_label(session.seat_row, session.seat_col)
            raise HTTPException(
                status.HTTP_409_CONFLICT,
                f"Seat {seat} is outside the new grid. Change the seat plan first.",
            )


def grid_text(exam: Exam) -> str:
    last_row = exams.seat_label(exam.rows - 1, 0)[0]
    return f"rows A to {last_row}, seats 1 to {exam.cols}"


@router.get("")
def list_exams(teacher: Teacher, db: Db) -> list[ExamSummary]:
    now = utcnow()

    def summary(exam: Exam) -> ExamSummary:
        final = [s.final_marks for s in exam.sessions if s.final_marks is not None]
        return ExamSummary(
            id=exam.id,
            title=exam.title,
            problem_title=exam.problem.title,
            status=exams.status(exam, now),
            students=len(exam.sessions),
            duration_minutes=exam.duration_minutes,
            test_marks=exam.test_marks,
            viva_marks=exam.viva_marks,
            created_at=exam.created_at,
            started_at=exam.started_at,
            ends_at=exam.ends_at,
            states=Counter(session.state for session in exam.sessions),
            needs_review=sum(
                any(question.needs_review for question in session.viva) for session in exam.sessions
            ),
            variants=len({session.variant_id for session in exam.sessions}),
            average=round(sum(final) / len(final), 2) if final else None,
        )

    return [summary(exam) for exam in db.scalars(select(Exam).order_by(Exam.id.desc()))]


def check_languages(problem: Problem, languages: list[str]) -> None:
    """An SQL problem is answered in SQL alone, and SQL answers nothing else: its tests are
    databases, not a program's input."""
    if (problem.original.solution_language == "sql") != ("sql" in languages):
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT,
            "An SQL problem is answered in SQL only, and SQL is only for SQL problems.",
        )
    if "sql" in languages and len(languages) > 1:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT, "An SQL exam can't offer other languages."
        )


@router.post("", status_code=status.HTTP_201_CREATED)
def create_exam(body: ExamIn, teacher: Teacher, db: Db) -> ExamOut:
    """A draft exam. Seat the students next, then start it."""
    check_languages(get_problem(db, body.problem_id), body.languages)
    exam = Exam(**body.model_dump(), variant_offset=exams.new_offset(), created_by=teacher.id)
    db.add(exam)
    db.commit()
    db.refresh(exam)
    return exam_out(db, exam)


@router.get("/{exam_id}")
def read_exam(exam_id: int, teacher: Teacher, db: Db) -> ExamOut:
    """The exam with every seated student. The live view asks for this every few seconds."""
    return exam_out(db, get_exam(db, exam_id))


@router.put("/{exam_id}")
def update_exam(exam_id: int, body: ExamIn, teacher: Teacher, db: Db) -> ExamOut:
    """Changes a draft. A new problem gives every seat a variant of that problem."""
    exam = get_exam(db, exam_id)
    not_started(exam, "change it")
    problem = get_problem(db, body.problem_id)
    check_languages(problem, body.languages)
    check_grid(exam, body.rows, body.cols)
    pool = pool_for(db, problem) if exam.sessions and problem is not exam.problem else None
    for field, value in body.model_dump().items():
        setattr(exam, field, value)
    exam.problem = problem
    if pool:
        exams.assign_variants(exam, pool)
    db.commit()
    return exam_out(db, exam)


@router.delete("/{exam_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_exam(exam_id: int, teacher: Teacher, db: Db) -> Response:
    exam = get_exam(db, exam_id)
    not_started(exam, "delete it")
    db.delete(exam)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.put("/{exam_id}/seats")
def plan_seats(exam_id: int, body: SeatPlanIn, teacher: Teacher, db: Db) -> ExamOut:
    """Replaces the seat plan. Students given no seat fill the free seats row by row, and
    every seat gets the variant the seat pattern picks for it."""
    exam = get_exam(db, exam_id)
    not_started(exam, "change the seat plan")

    rolls = [seat.roll_no.strip() for seat in body.students]
    repeated = sorted(roll for roll, count in Counter(rolls).items() if count > 1)
    if repeated:
        raise refuse(f"Listed more than once: {', '.join(repeated)}.")
    students = {
        user.roll_no: user
        for user in db.scalars(
            select(User).where(User.role == Role.student, User.roll_no.in_(rolls))
        )
    }
    unknown = [roll for roll in rolls if roll not in students]
    if unknown:
        raise refuse(f"No student has the roll number {', '.join(unknown)}.")

    seats: dict[str, tuple[int, int]] = {}
    taken: dict[tuple[int, int], str] = {}
    for roll, wanted in zip(rolls, body.students, strict=True):
        if not wanted.seat:
            continue
        seat = exams.parse_seat(wanted.seat)
        if seat is None:
            raise refuse(f'"{wanted.seat}" isn\'t a seat. Seats look like C4.')
        label = exams.seat_label(*seat)
        if not (0 <= seat[0] < exam.rows and 0 <= seat[1] < exam.cols):
            raise refuse(f"Seat {label} isn't in this lab, which has {grid_text(exam)}.")
        if seat in taken:
            raise refuse(f"Seat {label} is given to both {taken[seat]} and {roll}.")
        seats[roll], taken[seat] = seat, roll
    free = (
        (row, col)
        for row in range(exam.rows)
        for col in range(exam.cols)
        if (row, col) not in taken
    )
    for roll in rolls:
        if roll not in seats:
            seat = next(free, None)
            if seat is None:
                raise refuse(f"There are more students than seats ({exam.rows * exam.cols}).")
            seats[roll] = seat

    pool = pool_for(db, exam.problem)
    exam.sessions.clear()
    db.flush()  # so a student seated again doesn't clash with their old row
    for roll in rolls:
        row, col = seats[roll]
        exam.sessions.append(
            ExamSession(
                student=students[roll],
                seat_row=row,
                seat_col=col,
                variant=exams.variant_for_seat(row, col, pool, exam.variant_offset),
            )
        )
    db.commit()
    db.refresh(exam)
    return exam_out(db, exam)


@router.post("/{exam_id}/start")
def start_exam(exam_id: int, teacher: Teacher, db: Db) -> ExamOut:
    """Starts the clock for everyone. Students then see their question and can begin."""
    exam = get_exam(db, exam_id)
    not_started(exam, "start it again")
    if not exam.sessions:
        raise HTTPException(status.HTTP_409_CONFLICT, "Seat the students first.")
    check_languages(exam.problem, exam.languages)
    # The problem's tests or the teacher's approvals may have changed since the seating
    pool = {variant.id for variant in exams.variant_pool(db, exam.problem)}
    unusable = {s.variant for s in exam.sessions if s.variant_id not in pool}
    for approved, problem in (
        (False, "is no longer approved"),
        (True, "no longer passes its own tests"),
    ):
        numbers = sorted(variant.number for variant in unusable if variant.approved == approved)
        if numbers:
            names = ", ".join(f"V{number}" for number in numbers)
            raise HTTPException(
                status.HTTP_409_CONFLICT,
                f"The solution of {names} {problem}. Fix it, then seat the students again."
                if approved
                else f"{names} {problem}. Approve it again, or seat the students again.",
            )
    exams.start(exam, utcnow())
    db.commit()
    return exam_out(db, exam)


@router.post("/{exam_id}/end")
def end_exam(exam_id: int, teacher: Teacher, db: Db) -> ExamOut:
    """Ends the exam now for everyone; the server hands in each student's last autosave."""
    exam = get_exam(db, exam_id)
    now = utcnow()
    if exams.status(exam, now) != "live":
        raise HTTPException(status.HTTP_409_CONFLICT, "The exam isn't running.")
    exams.end_now(exam, now)
    db.commit()
    return exam_out(db, exam)


@router.post("/{exam_id}/extend")
def extend_exam(exam_id: int, body: Minutes, teacher: Teacher, db: Db) -> ExamOut:
    """Gives every student who hasn't handed in yet more time."""
    exam = get_exam(db, exam_id)
    if exams.status(exam, utcnow()) != "live":
        raise HTTPException(status.HTTP_409_CONFLICT, "The exam isn't running.")
    exams.extend(exam.sessions, body.minutes)
    exam.ends_at = exams.as_utc(exam.ends_at) + timedelta(minutes=body.minutes)
    db.commit()
    return exam_out(db, exam)


@router.get("/{exam_id}/sessions/{session_id}")
def read_session(exam_id: int, session_id: int, teacher: Teacher, db: Db) -> SessionDetail:
    """One student: their latest code, how it grew, and what the exam page noticed."""
    exam = get_exam(db, exam_id)
    session = get_session(exam, session_id)
    events = db.scalars(
        select(IntegrityEvent)
        .where(IntegrityEvent.session_id == session.id)
        .order_by(IntegrityEvent.happened_at, IntegrityEvent.id)
    ).all()
    snapshots = db.execute(
        select(CodeSnapshot.saved_at, CodeSnapshot.language, func.length(CodeSnapshot.code))
        .where(CodeSnapshot.session_id == session.id)
        .order_by(CodeSnapshot.id)
    ).all()
    return SessionDetail(
        **session_fields(session, hint_counts(db, [session.id]), closest_matches(db, exam)),
        language=session.language,
        code=session.code,
        events=[EventOut.model_validate(event, from_attributes=True) for event in events],
        snapshots=[
            SnapshotOut(saved_at=saved_at, language=language, length=length)
            for saved_at, language, length in snapshots
        ],
    )


@router.post("/{exam_id}/sessions/{session_id}/extend")
def extend_session(
    exam_id: int, session_id: int, body: Minutes, teacher: Teacher, db: Db
) -> ExamOut:
    """Extra time for one student, say after their laptop crashed."""
    exam = get_exam(db, exam_id)
    session = get_session(exam, session_id)
    if exam.started_at is None:
        raise HTTPException(status.HTTP_409_CONFLICT, "The exam hasn't started yet.")
    if session.state not in exams.OPEN:
        raise HTTPException(status.HTTP_409_CONFLICT, "This student has already handed in.")
    exams.extend([session], body.minutes)
    db.commit()
    return exam_out(db, exam)
