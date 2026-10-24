from typing import Annotated, Literal

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.db import get_db
from app.sandbox import SandboxClient

router = APIRouter(tags=["health"])

Check = Literal["ok", "down"]


class Health(BaseModel):
    status: Literal["ok", "degraded"]
    database: Check
    sandbox: Check
    sandbox_version: str | None = None


def get_sandbox() -> SandboxClient:
    return SandboxClient()


@router.get("/health")
def health(
    db: Annotated[Session, Depends(get_db)],
    sandbox: Annotated[SandboxClient, Depends(get_sandbox)],
) -> Health:
    """Whether the API can reach the database and the code sandbox."""
    try:
        db.execute(text("SELECT 1"))
        database: Check = "ok"
    except SQLAlchemyError:
        database = "down"

    try:
        sandbox_version = sandbox.version()
        sandbox_check: Check = "ok"
    except Exception:
        sandbox_version = None
        sandbox_check = "down"

    return Health(
        status="ok" if database == sandbox_check == "ok" else "degraded",
        database=database,
        sandbox=sandbox_check,
        sandbox_version=sandbox_version,
    )
