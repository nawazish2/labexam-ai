"""Teacher routes for problems and their tests. A problem locks after its first submission,
because stored results point at its tests."""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import Problem, Role, Submission, TestCase
from app.security import require_role

router = APIRouter(
    prefix="/teacher/problems",
    tags=["teacher"],
    dependencies=[Depends(require_role(Role.teacher))],
)

DB = Annotated[Session, Depends(get_db)]


class ProblemIn(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    statement: str = Field(min_length=1)
    time_limit_ms: int = Field(2000, ge=100, le=10_000)
    memory_limit_mb: int = Field(256, ge=16, le=1024)


class ProblemChange(BaseModel):
    title: str | None = Field(None, min_length=1, max_length=200)
    statement: str | None = Field(None, min_length=1)
    time_limit_ms: int | None = Field(None, ge=100, le=10_000)
    memory_limit_mb: int | None = Field(None, ge=16, le=1024)


class NewCase(BaseModel):
    stdin: str = Field(max_length=100_000)
    expected_stdout: str = Field(max_length=100_000)
    is_sample: bool = False  # hidden unless the teacher ticks Sample


class CaseChange(BaseModel):
    stdin: str | None = Field(None, max_length=100_000)
    expected_stdout: str | None = Field(None, max_length=100_000)
    is_sample: bool | None = None


class CaseOut(BaseModel):
    id: int
    position: int
    stdin: str
    expected_stdout: str
    is_sample: bool


class ProblemAdmin(BaseModel):
    id: int
    title: str
    statement: str
    time_limit_ms: int
    memory_limit_mb: int
    locked: bool  # true once any submission exists
    tests: list[CaseOut]


class ProblemRow(BaseModel):
    id: int
    title: str
    sample_tests: int
    hidden_tests: int
    submissions: int


def get_problem(db: Session, problem_id: int) -> Problem:
    problem = db.get(Problem, problem_id)
    if problem is None:
        raise HTTPException(404, "Not found")
    return problem


def submission_count(db: Session, problem_id: int) -> int:
    return db.scalar(
        select(func.count()).select_from(Submission).where(Submission.problem_id == problem_id)
    )


def require_unlocked(db: Session, problem_id: int) -> None:
    if submission_count(db, problem_id):
        raise HTTPException(409, "This problem has submissions. Tests and limits are locked.")


def admin_view(db: Session, problem: Problem) -> ProblemAdmin:
    tests = db.scalars(
        select(TestCase).where(TestCase.problem_id == problem.id).order_by(TestCase.position)
    )
    return ProblemAdmin(
        id=problem.id,
        title=problem.title,
        statement=problem.statement,
        time_limit_ms=problem.time_limit_ms,
        memory_limit_mb=problem.memory_limit_mb,
        locked=submission_count(db, problem.id) > 0,
        tests=[CaseOut.model_validate(test, from_attributes=True) for test in tests],
    )


def get_case(db: Session, problem_id: int, test_id: int) -> TestCase:
    case = db.get(TestCase, test_id)
    if case is None or case.problem_id != problem_id:
        raise HTTPException(404, "Not found")
    return case


@router.get("")
def list_problems(db: DB) -> list[ProblemRow]:
    tests = {
        (problem_id, is_sample): count
        for problem_id, is_sample, count in db.execute(
            select(TestCase.problem_id, TestCase.is_sample, func.count()).group_by(
                TestCase.problem_id, TestCase.is_sample
            )
        )
    }
    submissions = dict(
        db.execute(
            select(Submission.problem_id, func.count()).group_by(Submission.problem_id)
        ).all()
    )
    return [
        ProblemRow(
            id=problem.id,
            title=problem.title,
            sample_tests=tests.get((problem.id, True), 0),
            hidden_tests=tests.get((problem.id, False), 0),
            submissions=submissions.get(problem.id, 0),
        )
        for problem in db.scalars(select(Problem).order_by(Problem.id))
    ]


@router.post("", status_code=201)
def create_problem(body: ProblemIn, db: DB) -> ProblemAdmin:
    problem = Problem(**body.model_dump())
    db.add(problem)
    db.commit()
    return admin_view(db, problem)


@router.get("/{problem_id}")
def read_problem(problem_id: int, db: DB) -> ProblemAdmin:
    return admin_view(db, get_problem(db, problem_id))


@router.patch("/{problem_id}")
def change_problem(problem_id: int, body: ProblemChange, db: DB) -> ProblemAdmin:
    problem = get_problem(db, problem_id)
    changes = body.model_dump(exclude_none=True)
    if "time_limit_ms" in changes or "memory_limit_mb" in changes:
        require_unlocked(db, problem_id)
    for field, value in changes.items():
        setattr(problem, field, value)
    db.commit()
    return admin_view(db, problem)


@router.delete("/{problem_id}", status_code=204)
def delete_problem(problem_id: int, db: DB) -> None:
    problem = get_problem(db, problem_id)
    require_unlocked(db, problem_id)
    for case in db.scalars(select(TestCase).where(TestCase.problem_id == problem_id)):
        db.delete(case)
    db.delete(problem)
    db.commit()


@router.post("/{problem_id}/tests", status_code=201)
def add_test(problem_id: int, body: NewCase, db: DB) -> ProblemAdmin:
    problem = get_problem(db, problem_id)
    require_unlocked(db, problem_id)
    last = db.scalar(select(func.max(TestCase.position)).where(TestCase.problem_id == problem_id))
    db.add(TestCase(problem_id=problem_id, position=(last or 0) + 1, **body.model_dump()))
    db.commit()
    return admin_view(db, problem)


@router.patch("/{problem_id}/tests/{test_id}")
def change_test(problem_id: int, test_id: int, body: CaseChange, db: DB) -> ProblemAdmin:
    problem = get_problem(db, problem_id)
    case = get_case(db, problem_id, test_id)
    require_unlocked(db, problem_id)
    for field, value in body.model_dump(exclude_none=True).items():
        setattr(case, field, value)
    db.commit()
    return admin_view(db, problem)


@router.delete("/{problem_id}/tests/{test_id}")
def delete_test(problem_id: int, test_id: int, db: DB) -> ProblemAdmin:
    problem = get_problem(db, problem_id)
    case = get_case(db, problem_id, test_id)
    require_unlocked(db, problem_id)
    db.delete(case)
    db.commit()
    return admin_view(db, problem)
