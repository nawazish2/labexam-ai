from sqlalchemy.exc import OperationalError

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
