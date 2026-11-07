from collections.abc import Callable
from typing import Annotated, Literal

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import get_db
from app.grading import run_grade_job
from app.models import (
    Job,
    JobStatus,
    JudgeResult,
    Problem,
    Role,
    Submission,
    TestCase,
    User,
)
from app.security import current_user, require_role

router = APIRouter(prefix="/submissions", tags=["submissions"])

Language = Literal["c", "cpp", "java", "python"]


class NewSubmission(BaseModel):
    problem_id: int
    language: Language
    source: str


class TestOut(BaseModel):
    position: int
    is_sample: bool
    passed: bool
    status: str
    # Filled for sample tests, and for teachers on every test
    stdin: str | None = None
    expected_stdout: str | None = None
    stdout: str | None = None


class SubmissionOut(BaseModel):
    id: int
    user_id: int
    problem_id: int
    language: str
    status: JobStatus
    marks: int | None
    tests_passed: int | None
    tests_total: int | None
    compile_error: str | None
    tests: list[TestOut]


def get_grader() -> Callable[[int], None]:
    return run_grade_job


def build_out(db: Session, submission: Submission, viewer: User) -> SubmissionOut:
    job = db.scalar(select(Job).where(Job.kind == "grade", Job.ref_id == submission.id))
    rows = db.execute(
        select(JudgeResult, TestCase)
        .join(TestCase, TestCase.id == JudgeResult.test_case_id)
        .where(JudgeResult.submission_id == submission.id)
        .order_by(TestCase.position)
    ).all()
    tests = []
    for result, case in rows:
        item = TestOut(
            position=case.position,
            is_sample=case.is_sample,
            passed=result.passed,
            status=result.status,
        )
        if case.is_sample or viewer.role == Role.teacher:
            item.stdin, item.expected_stdout, item.stdout = (
                case.stdin,
                case.expected_stdout,
                result.stdout,
            )
        tests.append(item)
    return SubmissionOut(
        id=submission.id,
        user_id=submission.user_id,
        problem_id=submission.problem_id,
        language=submission.language,
        status=job.status if job else JobStatus.pending,
        marks=submission.marks,
        tests_passed=submission.tests_passed,
        tests_total=submission.tests_total,
        compile_error=submission.compile_error,
        tests=tests,
    )


@router.post("", status_code=201)
def create_submission(
    body: NewSubmission,
    background: BackgroundTasks,
    student: Annotated[User, Depends(require_role(Role.student))],
    db: Annotated[Session, Depends(get_db)],
    grader: Annotated[Callable[[int], None], Depends(get_grader)],
) -> SubmissionOut:
    if db.get(Problem, body.problem_id) is None:
        raise HTTPException(404, "Problem not found")
    submission = Submission(user_id=student.id, **body.model_dump())
    db.add(submission)
    db.flush()
    job = Job(kind="grade", ref_id=submission.id, status=JobStatus.pending)
    db.add(job)
    db.commit()
    background.add_task(grader, job.id)
    return build_out(db, submission, student)


@router.get("")
def list_submissions(
    user: Annotated[User, Depends(current_user)], db: Annotated[Session, Depends(get_db)]
) -> list[SubmissionOut]:
    query = select(Submission).order_by(Submission.id.desc())
    if user.role == Role.student:
        query = query.where(Submission.user_id == user.id)
    return [build_out(db, s, user) for s in db.scalars(query)]


@router.get("/{submission_id}")
def read_submission(
    submission_id: int,
    user: Annotated[User, Depends(current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> SubmissionOut:
    submission = db.get(Submission, submission_id)
    if submission is None or (user.role == Role.student and submission.user_id != user.id):
        # 404, not 403: the id of another student's submission stays private
        raise HTTPException(404, "Not found")
    return build_out(db, submission, user)
