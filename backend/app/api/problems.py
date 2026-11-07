from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import Problem, TestCase, User
from app.security import current_user

router = APIRouter(prefix="/problems", tags=["problems"])


class ProblemItem(BaseModel):
    id: int
    title: str


class SampleTest(BaseModel):
    stdin: str
    expected_stdout: str


class ProblemOut(ProblemItem):
    statement: str
    samples: list[SampleTest]


@router.get("")
def list_problems(
    _: Annotated[User, Depends(current_user)], db: Annotated[Session, Depends(get_db)]
) -> list[ProblemItem]:
    return [
        ProblemItem(id=p.id, title=p.title)
        for p in db.scalars(select(Problem).order_by(Problem.id))
    ]


@router.get("/{problem_id}")
def read_problem(
    problem_id: int,
    _: Annotated[User, Depends(current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> ProblemOut:
    problem = db.get(Problem, problem_id)
    if problem is None:
        raise HTTPException(404, "Not found")
    samples = db.scalars(
        select(TestCase)
        .where(TestCase.problem_id == problem_id, TestCase.is_sample)
        .order_by(TestCase.position)
    )
    return ProblemOut(
        id=problem.id,
        title=problem.title,
        statement=problem.statement,
        samples=[SampleTest(stdin=t.stdin, expected_stdout=t.expected_stdout) for t in samples],
    )
