from typing import Annotated, Literal

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app import detector, speech
from app.db import get_db
from app.llm import LLMClient
from app.sandbox import SandboxClient

router = APIRouter(tags=["health"])

Check = Literal["ok", "down"]


class Health(BaseModel):
    status: Literal["ok", "degraded"]
    database: Check
    sandbox: Check
    sandbox_version: str | None = None
    # Needed for variants and the viva, not to run an exam, so it doesn't make status degraded.
    # no_model: Ollama runs but the model isn't pulled.
    ollama: Literal["ok", "no_model", "down"]
    ollama_model: str
    # The AI-code detector's files are in place (app/detector.py). Off just means no hint.
    detector: Literal["ok", "off"] = "off"
    # Whisper's model for spoken viva answers is downloaded (python -m app.speech download).
    # Without it students type their answers.
    speech: Literal["ok", "no_model"] = "no_model"


def get_sandbox() -> SandboxClient:
    return SandboxClient()


def get_llm() -> LLMClient:
    return LLMClient()


@router.get("/health")
def health(
    db: Annotated[Session, Depends(get_db)],
    sandbox: Annotated[SandboxClient, Depends(get_sandbox)],
    llm: Annotated[LLMClient, Depends(get_llm)],
) -> Health:
    """Whether the API can reach the database, the code sandbox and Ollama."""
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
        ollama=llm.status(),
        ollama_model=llm.model,
        detector="ok" if detector.installed() else "off",
        speech="ok" if speech.downloaded() else "no_model",
    )
