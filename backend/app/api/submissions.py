"""Running code against a variant's tests. Grading happens in the background worker, so posting
code returns at once with a queued submission; the page then asks for it until it is graded.

For now only teachers use these, to try code before an exam. Students' answers will come in
through the exam routes, which reuse app.grading."""

from datetime import datetime

from fastapi import APIRouter, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy import select

from app import jobs
from app.api.problems import MAX_TEXT, Db, LanguageName
from app.auth import Teacher
from app.grading import submit
from app.models import (
    Answer,
    ExamSession,
    JobKind,
    SessionState,
    Submission,
    SubmissionKind,
    SubmissionStatus,
    Variant,
    Verdict,
)

router = APIRouter(tags=["submissions"])


class CodeIn(BaseModel):
    language: LanguageName
    source: str = Field(min_length=1, max_length=MAX_TEXT)


class ResultOut(BaseModel):
    test_case_id: int
    position: int
    sample: bool
    input: str
    expected_output: str
    verdict: Verdict
    time_ms: int
    memory_kb: int
    output: str
    stderr: str


class SubmissionOut(BaseModel):
    id: int
    variant_id: int
    kind: SubmissionKind
    language: str
    source: str
    status: SubmissionStatus
    # Hidden tests only
    passed: int | None
    total: int | None
    compile_output: str | None
    error: str | None
    created_at: datetime
    graded_at: datetime | None
    results: list[ResultOut]


def submission_out(submission: Submission) -> SubmissionOut:
    return SubmissionOut(
        id=submission.id,
        variant_id=submission.variant_id,
        kind=submission.kind,
        language=submission.language,
        source=submission.source,
        status=submission.status,
        passed=submission.passed,
        total=submission.total,
        compile_output=submission.compile_output,
        error=submission.error,
        created_at=submission.created_at,
        graded_at=submission.graded_at,
        results=[
            ResultOut(
                test_case_id=result.test_case_id,
                position=result.test_case.position,
                sample=result.test_case.sample,
                input=result.test_case.input,
                expected_output=result.test_case.expected_output,
                verdict=result.verdict,
                time_ms=result.time_ms,
                memory_kb=result.memory_kb,
                output=result.output,
                stderr=result.stderr,
            )
            for result in sorted(submission.results, key=lambda result: result.test_case.position)
        ],
    )


def get_submission(db: Db, submission_id: int) -> Submission:
    submission = db.get(Submission, submission_id)
    if submission is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "There is no such submission.")
    return submission


@router.post("/variants/{variant_id}/submissions", status_code=status.HTTP_202_ACCEPTED)
def run_code(variant_id: int, body: CodeIn, teacher: Teacher, db: Db) -> SubmissionOut:
    """Queues the teacher's code to run on every test of the variant."""
    variant = db.get(Variant, variant_id)
    if variant is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "There is no such variant.")
    submission = submit(
        db, variant, teacher, SubmissionKind.teacher_run, body.language, body.source
    )
    db.commit()
    db.refresh(submission)
    return submission_out(submission)


@router.get("/submissions/{submission_id}")
def read_submission(submission_id: int, teacher: Teacher, db: Db) -> SubmissionOut:
    """The submission with how it did on each test, samples included."""
    return submission_out(get_submission(db, submission_id))


@router.post("/submissions/{submission_id}/regrade", status_code=status.HTTP_202_ACCEPTED)
def regrade(submission_id: int, teacher: Teacher, db: Db) -> SubmissionOut:
    """Grades the submission again, for when the sandbox failed or a test was fixed."""
    submission = get_submission(db, submission_id)
    session = db.scalar(
        select(ExamSession)
        .join(Answer, Answer.session_id == ExamSession.id)
        .where(Answer.submission_id == submission_id)
        .with_for_update()
    )
    if session is not None and session.state == SessionState.finalised:
        raise HTTPException(
            status.HTTP_409_CONFLICT, "These marks are signed off. Reopen them to regrade."
        )
    if session is not None:
        db.refresh(submission)
    if submission.status in (SubmissionStatus.queued, SubmissionStatus.grading):
        raise HTTPException(status.HTTP_409_CONFLICT, "This submission is already being graded.")
    submission.status = SubmissionStatus.queued
    submission.error = None
    jobs.enqueue(db, JobKind.grade, submission.id)
    db.commit()
    return submission_out(submission)
