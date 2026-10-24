import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app import models  # noqa: F401  (registers every table on Base.metadata)
from app.db import Base
from app.main import app


@pytest.fixture
def engine():
    """A fresh in-memory database with every table, shared by all sessions in one test."""
    engine = create_engine(
        "sqlite://", poolclass=StaticPool, connect_args={"check_same_thread": False}
    )
    Base.metadata.create_all(engine)
    yield engine
    engine.dispose()


@pytest.fixture
def sqlite_db(engine):
    with Session(engine, expire_on_commit=False) as session:
        yield session


@pytest.fixture
def client():
    yield TestClient(app)
    app.dependency_overrides.clear()
