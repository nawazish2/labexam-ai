"""The viva. Students answer questions on their own code after handing it in; the teacher
reads every answer, changes any score (each change goes to the audit log with a reason) and
signs off the final marks. See app/viva.py for how questions are written and scored."""

from datetime import datetime
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, UploadFile, status
from pydantic import BaseModel, Field, StringConstraints
from sqlalchemy import select
from sqlalchemy.orm import Session

from app import jobs, speech, viva
from app.api.exams import MarksOut, get_exam, get_session, marks_out
from app.api.health import get_sandbox
from app.api.problems import Db
from app.api.student import catch_up, my_session
from app.auth import Student, Teacher
from app.models import (
    Answer,
    ExamSession,
    JobKind,
    ScoreChange,
    ScoredBy,
    SessionState,
    User,
    VivaKind,
    VivaQuestion,
    utcnow,
)
from app.sandbox import SandboxClient

student_router = APIRouter(prefix="/student/exams/{exam_id}/viva", tags=["viva"])
teacher_router = APIRouter(prefix="/exams/{exam_id}/sessions/{session_id}", tags=["viva"])

Sandbox = Annotated[SandboxClient, Depends(get_sandbox)]
Reason = Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=1000)]


class StudentQuestion(BaseModel):
    id: int
    # Which exam question's answer it is about: 0 for Q1
    about: int | None
    kind: VivaKind
    question: str
    # The input to predict the output for, on predict questions
    input: str | None
    answer: str | None
    answer_mode: str | None
    # Spoken answers: "pending" while being written down, "done", or "failed" (type it instead)
    transcript: str | None
    answered_at: datetime | None


class StudentViva(BaseModel):
    """`waiting` while the questions are being written (at most viva.WAIT), then the
    questions; `done` once answered, or when there is no viva."""

    state: Literal["none", "waiting", "answering", "done"]
    questions: list[StudentQuestion]
    # While waiting: how many students' questions are written before theirs
    ahead: int | None
    # While answering: when the viva's time runs out, by the server's clock
    deadline: datetime | None
    now: datetime
    finished_at: datetime | None
    # Shown only once the teacher signs off
    final_marks: float | None
    out_of: int


class AnswerIn(BaseModel):
    answer: str = Field(max_length=viva.MAX_ANSWER)


class ReviewQuestion(BaseModel):
    id: int
    position: int
    # Which exam question's answer it is about: 0 for Q1
    about: int | None
    kind: VivaKind
    question: str
    input: str | None
    expected: str | None
    answer: str | None
    answer_mode: str | None
    transcript: str | None
    answered_at: datetime | None
    score: float | None
    scored_by: ScoredBy | None
    reason: str | None
    needs_review: bool


REVIEW_FIELDS = [name for name in ReviewQuestion.model_fields if name != "about"]


class ChangeOut(BaseModel):
    what: str
    question_id: int | None
    # For "tests": which exam question, 0 for Q1
    position: int | None
    old: float | None
    new: float | None
    reason: str
    changed_by: str | None
    changed_at: datetime


class Review(BaseModel):
    session_id: int
    state: SessionState
    ready_at: datetime | None
    finished_at: datetime | None
    questions: list[ReviewQuestion]
    marks: MarksOut
    changes: list[ChangeOut]


class ScoreIn(BaseModel):
    score: Literal[0, 1, 2]
    reason: Reason


class TestsIn(BaseModel):
    answer_id: int
    marks: float | None = Field(
        description="Hidden-test marks out of the question's marks; empty to use the sandbox's"
    )
    reason: Reason


class SignOffIn(BaseModel):
    # Shown to the student as the teacher's remark, unless left as the default
    reason: Reason = viva.SIGNED_OFF


def about(question: VivaQuestion) -> int | None:
    return question.about.question.position if question.about else None


def student_view(db: Session, session: ExamSession) -> StudentViva:
    if session.state in (SessionState.not_started, SessionState.coding):
        state = "none"
    elif not viva.has_viva(session):
        state = "done" if session.state != SessionState.submitted else "none"
    elif session.state == SessionState.submitted:
        state = "waiting"
    elif session.state == SessionState.viva and session.viva_finished_at is None:
        state = "answering"
    else:
        state = "done"
    return StudentViva(
        state=state,
        questions=[
            StudentQuestion(
                id=question.id,
                about=about(question),
                kind=question.kind,
                question=question.question,
                input=question.input,
                answer=question.answer,
                answer_mode=question.answer_mode,
                transcript=question.transcript,
                answered_at=question.answered_at,
            )
            for question in session.viva
        ],
        ahead=viva.ahead(db, session) if state == "waiting" else None,
        deadline=viva.deadline(session) if state == "answering" else None,
        now=utcnow(),
        finished_at=session.viva_finished_at,
        final_marks=session.final_marks if session.state == SessionState.finalised else None,
        out_of=session.exam.test_marks + session.exam.viva_marks,
    )


def answering(db: Session, session: ExamSession) -> None:
    """Refuses unless the student is in the viva with time left. Time that has just run out
    ends the viva here, without waiting for the worker's sweep."""
    now = utcnow()
    if (
        session.state == SessionState.viva
        and session.viva_finished_at is None
        and viva.time_is_up(session, now)
    ):
        viva.finish(db, session, now)
        db.commit()
        raise HTTPException(
            status.HTTP_409_CONFLICT, "Time is up. Your answers so far were sent to be scored."
        )
    if session.state != SessionState.viva or session.viva_finished_at is not None:
        started = session.state not in (
            SessionState.not_started,
            SessionState.coding,
            SessionState.submitted,
        )
        message = "Your viva is over." if started else "Your viva hasn't started."
        raise HTTPException(status.HTTP_409_CONFLICT, message)


@student_router.get("")
def read_my_viva(exam_id: int, student: Student, db: Db, sandbox: Sandbox) -> StudentViva:
    """The viva page asks this every few seconds while it waits for the questions. If the
    model is too slow, the student gets the fallback questions instead of waiting on."""
    now = utcnow()
    session = my_session(db, exam_id, student)
    catch_up(db, session, now)
    if (
        session.state == SessionState.submitted
        and viva.has_viva(session)
        and not session.viva
        and viva.waited_enough(db, session, now)
    ):
        viva.fall_back(db, session.id, sandbox)
        db.refresh(session)
    if (
        session.state == SessionState.viva
        and session.viva_finished_at is None
        and viva.time_is_up(session, now)
    ):
        db.refresh(session, with_for_update=True)
        if session.viva_finished_at is None:
            viva.finish(db, session, now)
        db.commit()
    return student_view(db, session)


def my_question(session: ExamSession, question_id: int) -> VivaQuestion:
    question = next((q for q in session.viva if q.id == question_id), None)
    if question is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "There is no such question.")
    return question


@student_router.put("/{question_id}")
def answer_question(
    exam_id: int, question_id: int, body: AnswerIn, student: Student, db: Db
) -> StudentViva:
    """Saves a typed answer, in place of any spoken one; it can be changed until the student
    finishes the viva."""
    session = my_session(db, exam_id, student, lock=True)
    answering(db, session)
    question = my_question(session, question_id)
    speech.forget(question)
    question.answer = body.answer
    question.answer_mode = "typed"
    question.transcript = None
    question.answered_at = utcnow()
    db.commit()
    return student_view(db, session)


@student_router.post("/{question_id}/audio", status_code=status.HTTP_202_ACCEPTED)
async def record_answer(
    exam_id: int, question_id: int, audio: UploadFile, student: Student, db: Db
) -> StudentViva:
    """A spoken answer. It is written down in the background (transcript "pending", then
    "done"), and the recording deleted; recording again replaces it."""
    content_type = (audio.content_type or "").split(";")[0].strip()
    if content_type not in speech.FORMATS:
        raise HTTPException(
            status.HTTP_415_UNSUPPORTED_MEDIA_TYPE, "Record the answer as WebM, Ogg, MP4 or WAV."
        )
    data = await audio.read(speech.MAX_BYTES + 1)
    if len(data) > speech.MAX_BYTES:
        raise HTTPException(
            status.HTTP_413_CONTENT_TOO_LARGE, "That recording is too long; keep it under a minute."
        )
    if not data:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "The recording is empty.")
    session = my_session(db, exam_id, student, lock=True)
    answering(db, session)
    question = my_question(session, question_id)
    speech.keep(question, data, content_type)
    question.answered_at = utcnow()
    jobs.enqueue(db, JobKind.transcribe, question.id)
    db.commit()
    return student_view(db, session)


@student_router.post("/finish")
def finish_viva(exam_id: int, student: Student, db: Db) -> StudentViva:
    """Ends the viva and sends the answers to be scored. There is no going back."""
    session = my_session(db, exam_id, student, lock=True)
    answering(db, session)
    if any(question.transcript == "pending" for question in session.viva):
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            "Your spoken answer is still being written down. Finish in a few seconds.",
        )
    viva.finish(db, session, utcnow())
    db.commit()
    return student_view(db, session)


def change(
    db: Session,
    session: ExamSession,
    teacher: User,
    what: str,
    old: float | None,
    new: float | None,
    reason: str,
    question: VivaQuestion | None = None,
    answer: Answer | None = None,
) -> None:
    db.add(
        ScoreChange(
            session_id=session.id,
            what=what,
            question_id=question.id if question else None,
            answer_id=answer.id if answer else None,
            old=old,
            new=new,
            reason=reason,
            changed_by=teacher.id,
        )
    )


def review(db: Session, session: ExamSession) -> Review:
    positions = {answer.id: answer.question.position for answer in session.answers}
    changes = db.execute(
        select(ScoreChange, User.name)
        .outerjoin(User, User.id == ScoreChange.changed_by)
        .where(ScoreChange.session_id == session.id)
        .order_by(ScoreChange.id)
    ).all()
    return Review(
        session_id=session.id,
        state=session.state,
        ready_at=session.viva_ready_at,
        finished_at=session.viva_finished_at,
        questions=[
            ReviewQuestion(
                **{name: getattr(question, name) for name in REVIEW_FIELDS},
                about=about(question),
            )
            for question in session.viva
        ],
        marks=marks_out(session),
        changes=[
            ChangeOut(
                what=item.what,
                question_id=item.question_id,
                position=positions.get(item.answer_id),
                old=item.old,
                new=item.new,
                reason=item.reason,
                changed_by=name,
                changed_at=item.changed_at,
            )
            for item, name in changes
        ],
    )


def teachers_session(db: Session, exam_id: int, session_id: int) -> ExamSession:
    return get_session(get_exam(db, exam_id), session_id)


def not_signed_off(session: ExamSession) -> None:
    if session.state == SessionState.finalised:
        raise HTTPException(
            status.HTTP_409_CONFLICT, "These marks are signed off. Reopen them to change them."
        )


@teacher_router.get("/viva")
def read_viva(exam_id: int, session_id: int, teacher: Teacher, db: Db) -> Review:
    """Every question with what a good answer covers, the answer, its score and why, the
    marks, and every change made to them."""
    return review(db, teachers_session(db, exam_id, session_id))


@teacher_router.put("/viva/{question_id}")
def score_answer(
    exam_id: int, session_id: int, question_id: int, body: ScoreIn, teacher: Teacher, db: Db
) -> Review:
    session = teachers_session(db, exam_id, session_id)
    not_signed_off(session)
    question = next((q for q in session.viva if q.id == question_id), None)
    if question is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "There is no such question.")
    if session.state != SessionState.scored:
        raise HTTPException(
            status.HTTP_409_CONFLICT, "Wait until the viva is over and scored, or end it first."
        )
    change(db, session, teacher, "viva", question.score, body.score, body.reason, question)
    question.score, question.scored_by, question.reason = body.score, ScoredBy.teacher, body.reason
    question.needs_review = False
    db.commit()
    return review(db, session)


@teacher_router.put("/tests")
def set_test_marks(
    exam_id: int, session_id: int, body: TestsIn, teacher: Teacher, db: Db
) -> Review:
    """Replaces the sandbox's hidden-test marks for one answer, for example after reading the
    code."""
    session = teachers_session(db, exam_id, session_id)
    not_signed_off(session)
    answer = next((a for a in session.answers if a.id == body.answer_id), None)
    if answer is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "This student has no such answer.")
    out_of = answer.question.marks
    if body.marks is not None and not 0 <= body.marks <= out_of:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT,
            f"Test marks for {answer.question.label} go from 0 to {out_of}.",
        )
    old = viva.test_marks(answer)
    answer.test_override = None if body.marks is None else round(body.marks, 2)
    change(db, session, teacher, "tests", old, viva.test_marks(answer), body.reason, None, answer)
    db.commit()
    return review(db, session)


@teacher_router.post("/viva/end")
def end_viva(exam_id: int, session_id: int, teacher: Teacher, db: Db) -> Review:
    """Ends a viva the student left unfinished; what they answered is scored."""
    session = teachers_session(db, exam_id, session_id)
    if session.state != SessionState.viva or session.viva_finished_at is not None:
        raise HTTPException(status.HTTP_409_CONFLICT, "This student isn't in the viva.")
    viva.finish(db, session, utcnow())
    db.commit()
    return review(db, session)


@teacher_router.post("/finalise")
def sign_off(
    exam_id: int, session_id: int, teacher: Teacher, db: Db, body: SignOffIn | None = None
) -> Review:
    """Signs off the marks. Every viva answer must have a score and the tests must be graded."""
    session = teachers_session(db, exam_id, session_id)
    db.refresh(session, with_for_update=True)
    not_signed_off(session)
    if session.state != SessionState.scored:
        raise HTTPException(
            status.HTTP_409_CONFLICT, "This student hasn't finished the exam and viva yet."
        )
    total = viva.marks(session).total
    if total is None:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            "Some marks aren't ready: score every viva answer marked for review, and wait "
            "for the hidden tests (or set the test marks yourself).",
        )
    session.final_marks = total
    session.finalised_at = utcnow()
    session.state = SessionState.finalised
    change(db, session, teacher, "final", None, total, (body or SignOffIn()).reason)
    db.commit()
    return review(db, session)


@teacher_router.post("/reopen")
def reopen(exam_id: int, session_id: int, body: SignOffIn, teacher: Teacher, db: Db) -> Review:
    """Takes back a sign-off so the marks can change; the reason is logged."""
    session = teachers_session(db, exam_id, session_id)
    if session.state != SessionState.finalised:
        raise HTTPException(status.HTTP_409_CONFLICT, "These marks aren't signed off.")
    change(db, session, teacher, "reopened", session.final_marks, None, body.reason)
    session.final_marks = session.finalised_at = None
    session.state = SessionState.scored
    db.commit()
    return review(db, session)
