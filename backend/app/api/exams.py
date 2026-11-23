"""Exams for the teacher: set one up with one to four questions, seat the students (each seat
gets its own version of every question), start it, give extra time, end it, and follow every
student's progress."""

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
    Answer,
    CodeSnapshot,
    CopyCheck,
    CopyCheckStatus,
    Exam,
    ExamQuestion,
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


class QuestionIn(BaseModel):
    problem_id: int
    # What this question's hidden tests are worth
    marks: int = Field(10, ge=1, le=100)


class ExamIn(BaseModel):
    title: Title
    # Q1, Q2, ... in order
    questions: list[QuestionIn] = Field(min_length=1, max_length=exams.MAX_QUESTIONS)
    duration_minutes: int = Field(ge=5, le=360)
    languages: list[LanguageName] = Field(min_length=1, max_length=5)
    rows: int = Field(6, ge=1, le=26)
    cols: int = Field(8, ge=1, le=20)
    # What the viva is worth; 0 means no viva
    viva_marks: int = Field(10, ge=0, le=100)

    @field_validator("languages")
    @classmethod
    def without_repeats(cls, languages: list[str]) -> list[str]:
        return list(dict.fromkeys(languages))

    @field_validator("questions")
    @classmethod
    def different_problems(cls, questions: list[QuestionIn]) -> list[QuestionIn]:
        ids = [question.problem_id for question in questions]
        if len(set(ids)) < len(ids):
            raise ValueError("each question must be a different problem")
        return questions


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
    """A student's answer to one question."""

    id: int
    # 0 for Q1
    position: int
    variant_id: int
    variant_number: int
    language: str | None
    saved_at: datetime | None
    # Empty until handed in, and for a question handed in without code
    submission_id: int | None
    status: SubmissionStatus | None
    # Hidden tests only
    passed: int | None
    total: int | None
    # This question's test marks so far, out of its marks
    marks: float | None
    out_of: int
    set_by_teacher: bool
    # The AI-code detector's score, 0 to 1, and whether it reaches the model's threshold
    ai_score: float | None
    ai_flagged: bool | None
    # The closest copy-check match among answers to the same question; see SessionOut
    copy_match: float | None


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
    state: SessionState
    deadline: datetime | None
    started_at: datetime | None
    saved_at: datetime | None
    submitted_at: datetime | None
    auto_submitted: bool
    # One per question, in order
    answers: list[AnswerOut]
    marks: MarksOut
    # Viva answers the model couldn't score, which the teacher must
    needs_review: int
    # Hints for the teacher; they never change marks
    focus_lost: int
    pastes: int
    # The AI-code detector's highest score over the answers, 0 to 1, and whether any answer
    # reaches the model's threshold; empty without an answer or a detector
    ai_score: float | None
    ai_flagged: bool | None
    # The closest copy-check match over the answers, 0 when no pair reaches 30 %; empty until
    # the check has run and when it couldn't compare any of them
    copy_match: float | None


class ExamQuestionOut(BaseModel):
    id: int
    # 0 for Q1
    position: int
    problem_id: int
    problem_title: str
    marks: int
    # What it may be answered in
    languages: list[str]


class ExamOut(BaseModel):
    id: int
    title: str
    questions: list[ExamQuestionOut]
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
    # The problems of Q1, Q2, ...
    problem_titles: list[str]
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
    # Versions handed out across the seats, all questions together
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


class AnswerDetail(AnswerOut):
    code: str | None
    snapshots: list[SnapshotOut]


class SessionDetail(SessionOut):
    answers: list[AnswerDetail]
    events: list[EventOut]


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
    """Each answer's closest copy-check match by answer id, or None until the check is done."""
    check = db.scalar(
        select(CopyCheck).where(
            CopyCheck.exam_id == exam.id, CopyCheck.status == CopyCheckStatus.done
        )
    )
    if check is None:
        return None
    # Only answers JPlag actually compared get a number; one it skipped, or the only answer to
    # its question in its language, was never compared and stays empty rather than reading as
    # "no match"
    answered = copycheck.answered(exam)
    groups = Counter(copycheck.group(answer) for answer in answered)
    skipped = {item["answer_id"] for item in check.skipped}
    closest: dict[int, float] = {
        answer.id: 0
        for answer in answered
        if groups[copycheck.group(answer)] > 1 and answer.id not in skipped
    }
    pairs = db.execute(
        select(SimilarityPair.first_id, SimilarityPair.second_id, SimilarityPair.similarity).where(
            SimilarityPair.check_id == check.id
        )
    )
    for first, second, similarity in pairs:
        for answer_id in (first, second):
            closest[answer_id] = max(closest.get(answer_id, 0), similarity)
    return closest


def answer_fields(answer: Answer, closest: dict[int, float] | None) -> dict:
    graded = answer.submission
    detection = graded.detection if graded else None
    return {
        "id": answer.id,
        "position": answer.question.position,
        "variant_id": answer.variant_id,
        "variant_number": answer.variant.number,
        "language": answer.language,
        "saved_at": answer.saved_at,
        "submission_id": graded.id if graded else None,
        "status": graded.status if graded else None,
        "passed": graded.passed if graded else None,
        "total": graded.total if graded else None,
        "marks": viva.test_marks(answer),
        "out_of": answer.question.marks,
        "set_by_teacher": answer.test_override is not None,
        "ai_score": detection.score if detection else None,
        "ai_flagged": detection.flagged if detection else None,
        "copy_match": None if closest is None else closest.get(answer.id),
    }


def highest(values: list[float | None]) -> float | None:
    known = [value for value in values if value is not None]
    return max(known) if known else None


def session_fields(
    session: ExamSession,
    hints: Counter[tuple[int, str]],
    closest: dict[int, float] | None,
) -> dict:
    answers = [AnswerOut(**answer_fields(answer, closest)) for answer in session.answers]
    flags = [answer.ai_flagged for answer in answers if answer.ai_flagged is not None]
    return {
        "id": session.id,
        "student_id": session.student_id,
        "name": session.student.name,
        "roll_no": session.student.roll_no,
        "seat": exams.seat_label(session.seat_row, session.seat_col),
        "row": session.seat_row,
        "col": session.seat_col,
        "state": session.state,
        "deadline": session.deadline,
        "started_at": session.started_at,
        "saved_at": session.saved_at,
        "submitted_at": session.submitted_at,
        "auto_submitted": session.auto_submitted,
        "answers": answers,
        "marks": marks_out(session),
        "needs_review": sum(question.needs_review for question in session.viva),
        "focus_lost": hints[(session.id, "focus_lost")],
        "pastes": hints[(session.id, "paste")],
        "ai_score": highest([answer.ai_score for answer in answers]),
        "ai_flagged": any(flags) if flags else None,
        "copy_match": highest([answer.copy_match for answer in answers]),
    }


def question_out(question: ExamQuestion) -> ExamQuestionOut:
    return ExamQuestionOut(
        id=question.id,
        position=question.position,
        problem_id=question.problem_id,
        problem_title=question.problem.title,
        marks=question.marks,
        languages=exams.languages_for(question),
    )


def exam_out(db: Session, exam: Exam) -> ExamOut:
    now = utcnow()
    hints = hint_counts(db, [session.id for session in exam.sessions])
    closest = closest_matches(db, exam)
    return ExamOut(
        id=exam.id,
        title=exam.title,
        questions=[question_out(question) for question in exam.questions],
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


def pool_for(db: Session, question: ExamQuestion) -> list[Variant]:
    pool = exams.variant_pool(db, question.problem)
    if not pool:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            f"No approved version of {question.label} ({question.problem.title}) has passed "
            "its solution check yet, so there is nothing to give the students. Fix the "
            "problem's tests first.",
        )
    return pool


def pools_for(db: Session, exam: Exam) -> list[list[Variant]]:
    return [pool_for(db, question) for question in exam.questions]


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
            problem_titles=[question.problem.title for question in exam.questions],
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
            variants=len(
                {answer.variant_id for session in exam.sessions for answer in session.answers}
            ),
            average=round(sum(final) / len(final), 2) if final else None,
        )

    return [summary(exam) for exam in db.scalars(select(Exam).order_by(Exam.id.desc()))]


def check_languages(problems: list[Problem], languages: list[str]) -> None:
    """An SQL question is answered in SQL, and the others in the exam's other languages: SQL's
    tests are databases, not a program's input. So SQL is offered exactly when there is an
    SQL question, and another language exactly when there is another question."""
    sql = [exams.is_sql(problem) for problem in problems]
    if any(sql) != ("sql" in languages):
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT,
            "Offer SQL when a question is an SQL problem, and only then.",
        )
    if not all(sql) and not set(languages) - {"sql"}:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT,
            "Pick a programming language for the questions that aren't SQL.",
        )
    if all(sql) and len(languages) > 1:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT,
            "Every question is SQL, so the exam can't offer other languages.",
        )


def set_questions(db: Session, exam: Exam, body: ExamIn) -> bool:
    """Gives the exam the questions asked for. Returns whether the problems changed (rather
    than only their marks), in which case every seat needs new versions."""
    problems = [get_problem(db, question.problem_id) for question in body.questions]
    check_languages(problems, body.languages)
    if [question.problem_id for question in exam.questions] == [p.id for p in problems]:
        for question, wanted in zip(exam.questions, body.questions, strict=True):
            question.marks = wanted.marks
        return False
    for session in exam.sessions:
        session.answers.clear()
    exam.questions.clear()
    db.flush()  # so the new Q1 doesn't clash with the old one
    exam.questions = [
        ExamQuestion(
            position=position,
            problem=problem,
            marks=wanted.marks,
            variant_offset=exams.new_offset(),
        )
        for position, (problem, wanted) in enumerate(zip(problems, body.questions, strict=True))
    ]
    return True


@router.post("", status_code=status.HTTP_201_CREATED)
def create_exam(body: ExamIn, teacher: Teacher, db: Db) -> ExamOut:
    """A draft exam. Seat the students next, then start it."""
    exam = Exam(**body.model_dump(exclude={"questions"}), created_by=teacher.id)
    set_questions(db, exam, body)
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
    """Changes a draft. New questions give every seat new versions."""
    exam = get_exam(db, exam_id)
    not_started(exam, "change it")
    check_grid(exam, body.rows, body.cols)
    for field, value in body.model_dump(exclude={"questions"}).items():
        setattr(exam, field, value)
    if set_questions(db, exam, body) and exam.sessions:
        exams.assign_variants(exam, pools_for(db, exam))
    db.commit()
    db.refresh(exam)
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

    pools = pools_for(db, exam)
    exam.sessions.clear()
    db.flush()  # so a student seated again doesn't clash with their old row
    for roll in rolls:
        row, col = seats[roll]
        session = ExamSession(student=students[roll], seat_row=row, seat_col=col)
        session.answers = exams.answers_for_seat(session, exam.questions, pools)
        exam.sessions.append(session)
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
    check_languages([question.problem for question in exam.questions], exam.languages)
    # The problems' tests or the teacher's approvals may have changed since the seating
    for question in exam.questions:
        pool = {variant.id for variant in exams.variant_pool(db, question.problem)}
        unusable = {
            answer.variant
            for session in exam.sessions
            for answer in session.answers
            if answer.question_id == question.id and answer.variant_id not in pool
        }
        for approved, problem in (
            (False, "is no longer approved"),
            (True, "no longer passes its own tests"),
        ):
            numbers = sorted(v.number for v in unusable if v.approved == approved)
            if numbers:
                names = ", ".join(f"{question.label} V{number}" for number in numbers)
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
    now = utcnow()
    if exams.status(exam, now) != "live":
        raise HTTPException(status.HTTP_409_CONFLICT, "The exam isn't running.")
    exams.extend(exam.sessions, body.minutes, now)
    exam.ends_at = exams.as_utc(exam.ends_at) + timedelta(minutes=body.minutes)
    db.commit()
    return exam_out(db, exam)


@router.get("/{exam_id}/sessions/{session_id}")
def read_session(exam_id: int, session_id: int, teacher: Teacher, db: Db) -> SessionDetail:
    """One student: their latest code for every question, how it grew, and what the exam
    page noticed."""
    exam = get_exam(db, exam_id)
    session = get_session(exam, session_id)
    events = db.scalars(
        select(IntegrityEvent)
        .where(IntegrityEvent.session_id == session.id)
        .order_by(IntegrityEvent.happened_at, IntegrityEvent.id)
    ).all()
    snapshots = db.execute(
        select(
            CodeSnapshot.answer_id,
            CodeSnapshot.saved_at,
            CodeSnapshot.language,
            func.length(CodeSnapshot.code),
        )
        .where(CodeSnapshot.answer_id.in_([answer.id for answer in session.answers]))
        .order_by(CodeSnapshot.id)
    ).all()
    closest = closest_matches(db, exam)
    fields = session_fields(session, hint_counts(db, [session.id]), closest)
    fields["answers"] = [
        AnswerDetail(
            **answer_fields(answer, closest),
            code=answer.code,
            snapshots=[
                SnapshotOut(saved_at=saved_at, language=language, length=length)
                for answer_id, saved_at, language, length in snapshots
                if answer_id == answer.id
            ],
        )
        for answer in session.answers
    ]
    return SessionDetail(
        **fields,
        events=[EventOut.model_validate(event, from_attributes=True) for event in events],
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
    exams.extend([session], body.minutes, utcnow())
    db.commit()
    return exam_out(db, exam)
