"""The exam for the student: their own question (shown only once the exam starts), starting,
autosave, integrity events, practice runs on the sample tests, and handing in.

Hidden tests never leave the server: nothing here returns their inputs or expected outputs."""

from datetime import datetime
from typing import Literal

from fastapi import APIRouter, HTTPException, Response, status
from pydantic import BaseModel, Field
from sqlalchemy import exists, select
from sqlalchemy.orm import Session

from app import exams, grading, viva
from app.api.problems import MAX_TEXT, Db, FileOut, LanguageName, file_out
from app.auth import Student
from app.grading import Checker
from app.models import (
    ExamSession,
    IntegrityEvent,
    ScoreChange,
    SessionState,
    Submission,
    SubmissionKind,
    SubmissionStatus,
    User,
    Verdict,
    VivaKind,
    utcnow,
)

router = APIRouter(prefix="/student/exams", tags=["student"])

ExamStatus = Literal["draft", "live", "ended"]


class SampleOut(BaseModel):
    input: str
    expected_output: str


class QuestionOut(BaseModel):
    title: str
    statement: str
    time_limit_ms: int
    memory_limit_mb: int
    samples: list[SampleOut]
    # How outputs are compared, so the student knows how exact their numbers must be
    checker: Checker
    tolerance: float
    # The data files next to their program, with the first lines of each
    files: list[FileOut]


class ResultOut(BaseModel):
    status: SubmissionStatus
    # Hidden tests passed, once graded
    passed: int | None
    total: int | None


class MyExam(BaseModel):
    exam_id: int
    title: str
    exam_status: ExamStatus
    seat: str
    state: SessionState
    deadline: datetime | None
    # When the teacher started the exam
    started_at: datetime | None
    # Set once the teacher signs off the marks
    final_marks: float | None
    out_of: int


class StudentExamOut(MyExam):
    duration_minutes: int
    languages: list[str]
    test_marks: int
    viva_marks: int
    # The server's clock: time left is deadline minus now, whatever the laptop's clock says
    now: datetime
    # Empty until the exam starts
    question: QuestionOut | None
    language: str | None
    code: str | None
    saved_at: datetime | None
    submitted_at: datetime | None
    auto_submitted: bool
    result: ResultOut | None


class CodeIn(BaseModel):
    language: LanguageName
    code: str = Field(max_length=MAX_TEXT)


class Saved(BaseModel):
    saved_at: datetime
    deadline: datetime
    now: datetime


class EventIn(BaseModel):
    kind: exams.EventKind
    at: datetime = Field(description="When it happened, by the student's clock")
    chars: int | None = Field(None, ge=0, description="Characters pasted, for paste events")
    detail: str | None = Field(None, max_length=500)


class EventsIn(BaseModel):
    events: list[EventIn] = Field(min_length=1, max_length=200)


class RunResultOut(BaseModel):
    position: int
    input: str
    expected_output: str
    output: str
    stderr: str
    verdict: Verdict
    time_ms: int


class RunOut(BaseModel):
    id: int
    status: SubmissionStatus
    passed: int | None
    total: int | None
    compile_output: str | None
    error: str | None
    results: list[RunResultOut]


class SavedRunOut(RunOut):
    saved_at: datetime


class TestMarksOut(BaseModel):
    marks: float
    out_of: int
    # Hidden tests passed; how each one went, in order, without its input or output
    passed: int | None
    total: int | None
    verdicts: list[Verdict]
    # The teacher set these marks by hand after reading the code
    set_by_teacher: bool


class VivaMarkOut(BaseModel):
    position: int
    kind: VivaKind
    question: str
    answer: str | None
    score: float
    out_of: int
    feedback: str | None


class VivaMarksOut(BaseModel):
    marks: float
    out_of: int
    questions: list[VivaMarkOut]


class MyMarksOut(BaseModel):
    """The signed-off marks, for the student's "Your marks" page."""

    exam_id: int
    title: str
    seat: str
    question_title: str
    language: str | None
    started_at: datetime | None
    finalised_at: datetime
    signed_off_by: str | None
    total: float
    out_of: int
    tests: TestMarksOut
    viva: VivaMarksOut | None


def my_session(db: Session, exam_id: int, student: User, *, lock: bool = False) -> ExamSession:
    query = select(ExamSession).where(
        ExamSession.exam_id == exam_id, ExamSession.student_id == student.id
    )
    # Locked while changing it, so the worker's deadline sweep can't hand it in at the same time
    session = db.scalar(query.with_for_update() if lock else query)
    if session is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "You aren't seated in this exam.")
    return session


def catch_up(db: Session, session: ExamSession, now: datetime) -> None:
    """Hands in the code of a student whose time ran out before the worker got to them."""
    if session.state == SessionState.coding and not exams.still_open(session, now):
        db.refresh(session, with_for_update=True)
        if session.state == SessionState.coding:
            exams.hand_in(db, session, now, auto=True)
        db.commit()


def must_be_coding(db: Session, session: ExamSession, now: datetime) -> None:
    if session.state == SessionState.not_started:
        raise HTTPException(status.HTTP_409_CONFLICT, "Start the exam first.")
    catch_up(db, session, now)
    if session.state != SessionState.coding:
        message = (
            "Time is up. Your last saved code was handed in."
            if session.auto_submitted
            else "You have already handed in."
        )
        raise HTTPException(status.HTTP_409_CONFLICT, message)


def my_exam(session: ExamSession, now: datetime) -> dict:
    return {
        "exam_id": session.exam_id,
        "title": session.exam.title,
        "exam_status": exams.status(session.exam, now),
        "seat": exams.seat_label(session.seat_row, session.seat_col),
        "state": session.state,
        "deadline": session.deadline,
        "started_at": session.exam.started_at,
        "final_marks": session.final_marks if session.state == SessionState.finalised else None,
        "out_of": session.exam.test_marks + session.exam.viva_marks,
    }


def exam_view(session: ExamSession, now: datetime) -> StudentExamOut:
    exam, variant = session.exam, session.variant
    question = None
    if exam.started_at is not None:
        question = QuestionOut(
            title=variant.title or variant.problem.title,
            statement=variant.statement,
            time_limit_ms=variant.problem.time_limit_ms,
            memory_limit_mb=variant.problem.memory_limit_mb,
            samples=[
                SampleOut(input=test.input, expected_output=test.expected_output)
                for test in variant.tests
                if test.sample
            ],
            checker=variant.problem.checker,
            tolerance=variant.problem.tolerance,
            files=[file_out(file.name, file.content) for file in variant.problem.files],
        )
    answer = session.submission
    return StudentExamOut(
        **my_exam(session, now),
        duration_minutes=exam.duration_minutes,
        languages=exam.languages,
        test_marks=exam.test_marks,
        viva_marks=exam.viva_marks,
        now=now,
        question=question,
        language=session.language,
        code=session.code,
        saved_at=session.saved_at,
        submitted_at=session.submitted_at,
        auto_submitted=session.auto_submitted,
        result=ResultOut(status=answer.status, passed=answer.passed, total=answer.total)
        if answer
        else None,
    )


def run_out(run: Submission) -> RunOut:
    return RunOut(
        id=run.id,
        status=run.status,
        passed=run.passed,
        total=run.total,
        compile_output=run.compile_output,
        error=run.error,
        results=[
            RunResultOut(
                position=result.test_case.position,
                input=result.test_case.input,
                expected_output=result.test_case.expected_output,
                output=result.output,
                stderr=result.stderr,
                verdict=result.verdict,
                time_ms=result.time_ms,
            )
            for result in sorted(run.results, key=lambda result: result.test_case.position)
            # Only sample tests are ever run, but never risk showing a hidden one
            if result.test_case.sample
        ],
    )


def check_language(session: ExamSession, language: str) -> None:
    if language not in session.exam.languages:
        allowed = ", ".join(session.exam.languages)
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT, f"This exam allows only: {allowed}."
        )


@router.get("")
def list_my_exams(student: Student, db: Db) -> list[MyExam]:
    now = utcnow()
    sessions = db.scalars(
        select(ExamSession)
        .where(ExamSession.student_id == student.id)
        .order_by(ExamSession.exam_id.desc())
    )
    return [MyExam(**my_exam(session, now)) for session in sessions]


@router.get("/{exam_id}")
def read_my_exam(exam_id: int, student: Student, db: Db) -> StudentExamOut:
    """Everything the exam page needs, including the saved code after a refresh."""
    now = utcnow()
    session = my_session(db, exam_id, student)
    catch_up(db, session, now)
    return exam_view(session, now)


@router.post("/{exam_id}/start")
def start(exam_id: int, student: Student, db: Db) -> StudentExamOut:
    now = utcnow()
    session = my_session(db, exam_id, student, lock=True)
    if session.exam.started_at is None:
        raise HTTPException(status.HTTP_409_CONFLICT, "The exam hasn't started yet.")
    if session.state == SessionState.not_started:
        if not exams.still_open(session, now):
            raise HTTPException(status.HTTP_409_CONFLICT, "Time is up for this exam.")
        session.state = SessionState.coding
        session.started_at = now
        db.commit()
    return exam_view(session, now)


@router.put("/{exam_id}/code")
def save_code(exam_id: int, body: CodeIn, student: Student, db: Db) -> Saved:
    """The autosave, every 10 seconds while the student types."""
    now = utcnow()
    session = my_session(db, exam_id, student, lock=True)
    must_be_coding(db, session, now)
    check_language(session, body.language)
    exams.save_code(db, session, body.language, body.code, now)
    db.commit()
    return Saved(saved_at=now, deadline=session.deadline, now=now)


@router.post("/{exam_id}/events", status_code=status.HTTP_204_NO_CONTENT)
def record_events(exam_id: int, body: EventsIn, student: Student, db: Db) -> Response:
    """What the exam page noticed since its last report. Only hints for the teacher."""
    session = my_session(db, exam_id, student)
    if session.state == SessionState.not_started:
        raise HTTPException(status.HTTP_409_CONFLICT, "Start the exam first.")
    db.add_all(
        IntegrityEvent(
            session_id=session.id,
            kind=event.kind,
            chars=event.chars,
            detail=event.detail,
            happened_at=event.at,
        )
        for event in body.events
    )
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/{exam_id}/runs", status_code=status.HTTP_202_ACCEPTED)
def run_samples(exam_id: int, body: CodeIn, student: Student, db: Db) -> SavedRunOut:
    """Saves the code and runs it on the sample tests only. Marks never depend on this."""
    now = utcnow()
    session = my_session(db, exam_id, student, lock=True)
    must_be_coding(db, session, now)
    check_language(session, body.language)
    if not body.code.strip():
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Write some code first.")
    busy = db.scalar(
        select(
            exists().where(
                Submission.user_id == student.id,
                Submission.variant_id == session.variant_id,
                Submission.kind == SubmissionKind.sample_run,
                Submission.status.in_([SubmissionStatus.queued, SubmissionStatus.grading]),
            )
        )
    )
    if busy:
        raise HTTPException(
            status.HTTP_429_TOO_MANY_REQUESTS,
            "Your last run is still going. Try again when it finishes.",
        )
    exams.save_code(db, session, body.language, body.code, now)
    run = grading.submit(
        db, session.variant, student, SubmissionKind.sample_run, body.language, body.code
    )
    db.commit()
    db.refresh(run)
    return SavedRunOut(**run_out(run).model_dump(), saved_at=now)


@router.get("/{exam_id}/runs/{run_id}")
def read_run(exam_id: int, run_id: int, student: Student, db: Db) -> RunOut:
    session = my_session(db, exam_id, student)
    run = db.get(Submission, run_id)
    if (
        run is None
        or run.user_id != student.id
        or run.variant_id != session.variant_id
        or run.kind != SubmissionKind.sample_run
    ):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "There is no such run.")
    return run_out(run)


@router.post("/{exam_id}/submit")
def hand_in(exam_id: int, body: CodeIn, student: Student, db: Db) -> StudentExamOut:
    """Hands in the code for grading on the hidden tests. There is no second try."""
    now = utcnow()
    session = my_session(db, exam_id, student, lock=True)
    must_be_coding(db, session, now)
    check_language(session, body.language)
    exams.save_code(db, session, body.language, body.code, now)
    exams.hand_in(db, session, now)
    db.commit()
    return exam_view(session, now)


@router.get("/{exam_id}/marks")
def read_my_marks(exam_id: int, student: Student, db: Db) -> MyMarksOut:
    """The final marks with each viva question's score and feedback, once the teacher signs
    off. Before that there is nothing to show, so the marks can't change under the student."""
    session = my_session(db, exam_id, student)
    if session.state != SessionState.finalised or session.final_marks is None:
        raise HTTPException(status.HTTP_409_CONFLICT, "Your marks aren't signed off yet.")
    exam, answer = session.exam, session.submission
    marks = viva.marks(session)
    signed_off_by = db.scalar(
        select(User.name)
        .join(ScoreChange, ScoreChange.changed_by == User.id)
        .where(ScoreChange.session_id == session.id, ScoreChange.what == "final")
        .order_by(ScoreChange.id.desc())
        .limit(1)
    )
    verdicts = (
        [
            result.verdict
            for result in sorted(answer.results, key=lambda result: result.test_case.position)
            if not result.test_case.sample
        ]
        if answer
        else []
    )
    return MyMarksOut(
        exam_id=exam.id,
        title=exam.title,
        seat=exams.seat_label(session.seat_row, session.seat_col),
        question_title=session.variant.title or session.variant.problem.title,
        language=session.language,
        started_at=exam.started_at,
        finalised_at=session.finalised_at,
        signed_off_by=signed_off_by,
        total=session.final_marks,
        out_of=marks.out_of,
        tests=TestMarksOut(
            marks=marks.tests or 0,
            out_of=exam.test_marks,
            passed=answer.passed if answer else None,
            total=answer.total if answer else None,
            verdicts=verdicts,
            set_by_teacher=session.test_override is not None,
        ),
        viva=VivaMarksOut(
            marks=marks.viva or 0,
            out_of=exam.viva_marks,
            questions=[
                VivaMarkOut(
                    position=question.position,
                    kind=question.kind,
                    question=question.question,
                    answer=question.answer,
                    score=question.score or 0,
                    out_of=viva.FULL_SCORE,
                    feedback=question.reason,
                )
                for question in session.viva
            ],
        )
        if viva.has_viva(session)
        else None,
    )
