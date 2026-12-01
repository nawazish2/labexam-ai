"""The trial's results for a teacher, as `python -m app.trial export` writes them, for a server
that has no shell to run that in, such as a deployed one. `python -m app.rounds` uses it."""

from typing import Literal

from fastapi import APIRouter, HTTPException, status
from pydantic import BaseModel, Field

from app import trial
from app.api.problems import Db
from app.auth import Teacher

router = APIRouter(prefix="/trial", tags=["trial"])


class ScenarioIn(BaseModel):
    roll_no: str = Field(min_length=1, max_length=20)
    scenario: Literal["honest", "planted", "copy"]
    exam: int | None = None


class ResultsIn(BaseModel):
    # Left empty, every exam that has started
    exams: list[int] = Field([], max_length=200)
    scenarios: list[ScenarioIn] = Field([], max_length=2000)
    copy_at: float = Field(0.5, ge=0, le=1)


class ResultsOut(BaseModel):
    sessions: list[dict]
    pairs: list[dict]
    summary: list[dict]


@router.post("/results")
def trial_results(body: ResultsIn, teacher: Teacher, db: Db) -> ResultsOut:
    """One row per session, every copy-check pair and the counts by scenario. Nothing changes."""
    scenarios = trial.scenarios_from(row.model_dump() for row in body.scenarios)
    try:
        results = trial.collect(db, body.exams, scenarios, body.copy_at)
    except ValueError as error:
        raise HTTPException(status.HTTP_404_NOT_FOUND, str(error).capitalize() + ".") from error
    return ResultsOut(sessions=results.sessions, pairs=results.pairs, summary=results.summary)
