import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.api.health import get_sandbox
from app.db import get_db
from app.main import app


class FakeSandbox:
    def __init__(self, up: bool) -> None:
        self.up = up

    def version(self) -> str:
        if not self.up:
            raise ConnectionError("sandbox unreachable")
        return "v1.13.3"


class BrokenSession:
    def execute(self, *args, **kwargs):
        raise OperationalError("SELECT 1", {}, Exception("database unreachable"))


@pytest.fixture
def sqlite_db():
    engine = create_engine(
        "sqlite://", poolclass=StaticPool, connect_args={"check_same_thread": False}
    )
    with Session(engine) as session:
        yield session


@pytest.fixture
def client():
    yield TestClient(app)
    app.dependency_overrides.clear()


def test_health_ok(client, sqlite_db):
    app.dependency_overrides[get_db] = lambda: sqlite_db
    app.dependency_overrides[get_sandbox] = lambda: FakeSandbox(up=True)

    response = client.get("/api/health")

    assert response.status_code == 200
    assert response.json() == {
        "status": "ok",
        "database": "ok",
        "sandbox": "ok",
        "sandbox_version": "v1.13.3",
    }


def test_health_reports_sandbox_down(client, sqlite_db):
    app.dependency_overrides[get_db] = lambda: sqlite_db
    app.dependency_overrides[get_sandbox] = lambda: FakeSandbox(up=False)

    body = client.get("/api/health").json()

    assert body["status"] == "degraded"
    assert body["database"] == "ok"
    assert body["sandbox"] == "down"


def test_health_reports_database_down(client):
    app.dependency_overrides[get_db] = lambda: BrokenSession()
    app.dependency_overrides[get_sandbox] = lambda: FakeSandbox(up=True)

    body = client.get("/api/health").json()

    assert body["status"] == "degraded"
    assert body["database"] == "down"
