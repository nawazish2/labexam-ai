"""The copy check for the teacher: the pairs of answers JPlag found alike once the exam ended,
with both answers and the matching lines, and a way to run it again (see app/copycheck.py).
A pair is a hint to read; it never changes marks."""

from datetime import datetime
from typing import Literal

from fastapi import APIRouter, HTTPException, status
from pydantic import BaseModel
from sqlalchemy import select

from app import copycheck, exams
from app.api.exams import MarksOut, get_exam, marks_out
from app.api.problems import Db
from app.auth import Teacher
from app.models import Answer, CopyCheck, CopyCheckStatus, Exam

router = APIRouter(prefix="/exams", tags=["copy check"])


class AnswerSide(BaseModel):
    answer_id: int
    session_id: int
    name: str
    roll_no: str | None
    seat: str
    variant_number: int
    language: str
    code: str
    marks: MarksOut


class PairOut(BaseModel):
    id: int
    # Which question both answers are to: 0 for Q1
    position: int
    question_title: str
    # JPlag's average similarity, 0 to 1, and the larger one-sided share
    similarity: float
    max_similarity: float
    first: AnswerSide
    second: AnswerSide
    # Matching sections as 1-based inclusive line ranges: [first_start, first_end,
    # second_start, second_end]
    matches: list[list[int]]
    same_variant: bool
    # Seated next to each other, diagonals included
    neighbours: bool


class SkippedOut(BaseModel):
    answer_id: int
    session_id: int
    position: int
    name: str
    seat: str
    reason: str


class CopyCheckOut(BaseModel):
    # "waiting" until the exam ends and every student has handed in
    status: Literal["waiting", "pending", "running", "done", "failed"]
    # Answers compared, and those JPlag couldn't use
    answers: int
    skipped: list[SkippedOut]
    error: str | None
    queued_at: datetime | None
    finished_at: datetime | None
    pairs: list[PairOut]


def side(answer: Answer) -> AnswerSide:
    session = answer.session
    return AnswerSide(
        answer_id=answer.id,
        session_id=session.id,
        name=session.student.name,
        roll_no=session.student.roll_no,
        seat=exams.seat_label(session.seat_row, session.seat_col),
        variant_number=answer.variant.number,
        language=answer.submission.language,
        code=answer.submission.source,
        marks=marks_out(session),
    )


def check_of(db: Db, exam: Exam) -> CopyCheck | None:
    return db.scalar(select(CopyCheck).where(CopyCheck.exam_id == exam.id))


def check_out(exam: Exam, check: CopyCheck | None) -> CopyCheckOut:
    if check is None:
        return CopyCheckOut(
            status="waiting",
            answers=0,
            skipped=[],
            error=None,
            queued_at=None,
            finished_at=None,
            pairs=[],
        )
    answers = {answer.id: answer for session in exam.sessions for answer in session.answers}
    pairs = []
    if check.status == CopyCheckStatus.done:
        for pair in check.pairs:
            first, second = pair.first, pair.second
            pairs.append(
                PairOut(
                    id=pair.id,
                    position=first.question.position,
                    question_title=first.question.problem.title,
                    similarity=pair.similarity,
                    max_similarity=pair.max_similarity,
                    first=side(first),
                    second=side(second),
                    matches=pair.matches,
                    same_variant=first.variant_id == second.variant_id,
                    neighbours=abs(first.session.seat_row - second.session.seat_row) <= 1
                    and abs(first.session.seat_col - second.session.seat_col) <= 1,
                )
            )
    skipped = [
        SkippedOut(
            answer_id=answer.id,
            session_id=answer.session_id,
            position=answer.question.position,
            name=answer.session.student.name,
            seat=exams.seat_label(answer.session.seat_row, answer.session.seat_col),
            reason=item["reason"],
        )
        for item in check.skipped
        if (answer := answers.get(item["answer_id"])) is not None
    ]
    return CopyCheckOut(
        status=check.status.value,
        answers=check.answers,
        skipped=skipped if check.status == CopyCheckStatus.done else [],
        error=check.error,
        queued_at=check.queued_at,
        finished_at=check.finished_at,
        pairs=pairs,
    )


@router.get("/{exam_id}/copy-check")
def read_copy_check(exam_id: int, teacher: Teacher, db: Db) -> CopyCheckOut:
    """Pairs at or above 30 % similar, closest first, each with both answers. The worker
    runs the check by itself once every student has handed in."""
    exam = get_exam(db, exam_id)
    return check_out(exam, check_of(db, exam))


@router.post("/{exam_id}/copy-check")
def run_copy_check(exam_id: int, teacher: Teacher, db: Db) -> CopyCheckOut:
    """Runs the check again, say after it failed or after a regrade."""
    exam = get_exam(db, exam_id)
    if not copycheck.ready(exam):
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            "The copy check runs once the exam has ended and every student has handed in.",
        )
    check = check_of(db, exam)
    if check is not None and check.status in (CopyCheckStatus.pending, CopyCheckStatus.running):
        raise HTTPException(status.HTTP_409_CONFLICT, "The copy check is already running.")
    check = copycheck.queue(db, exam)
    db.commit()
    return check_out(exam, check)
