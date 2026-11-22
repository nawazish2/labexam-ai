from sqlalchemy.exc import OperationalError

from app.api.health import get_llm, get_sandbox
from app.config import get_settings
from app.db import get_db
from app.main import app
from tests.fakes import FakeLLM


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


def test_health_ok(client, sqlite_db, tmp_path, monkeypatch):
    # Empty model folders, whatever this machine has downloaded or copied into detector/model
    monkeypatch.setenv("HF_HOME", str(tmp_path))
    monkeypatch.setattr(get_settings(), "detector_dir", str(tmp_path / "detector"))
    app.dependency_overrides[get_db] = lambda: sqlite_db
    app.dependency_overrides[get_sandbox] = lambda: FakeSandbox(up=True)
    app.dependency_overrides[get_llm] = lambda: FakeLLM()

    response = client.get("/api/health")

    assert response.status_code == 200
    assert response.json() == {
        "status": "ok",
        "database": "ok",
        "sandbox": "ok",
        "sandbox_version": "v1.13.3",
        "ollama": "ok",
        "ollama_model": "fake-coder",
        "detector": "off",
        "speech": "no_model",
    }


def test_health_says_when_the_speech_model_is_downloaded(client, sqlite_db, tmp_path, monkeypatch):
    app.dependency_overrides[get_db] = lambda: sqlite_db
    app.dependency_overrides[get_sandbox] = lambda: FakeSandbox(up=True)
    app.dependency_overrides[get_llm] = lambda: FakeLLM()
    monkeypatch.setenv("HF_HOME", str(tmp_path))
    # The model this machine is set to use (CI uses "tiny")
    name = get_settings().whisper_model
    snapshot = tmp_path / "hub" / f"models--Systran--faster-whisper-{name}" / "snapshots" / "abc"
    snapshot.mkdir(parents=True)
    (snapshot / "model.bin").write_bytes(b"model")

    assert client.get("/api/health").json()["speech"] == "ok"


def test_health_reports_sandbox_down(client, sqlite_db):
    app.dependency_overrides[get_db] = lambda: sqlite_db
    app.dependency_overrides[get_sandbox] = lambda: FakeSandbox(up=False)
    app.dependency_overrides[get_llm] = lambda: FakeLLM()

    body = client.get("/api/health").json()

    assert body["status"] == "degraded"
    assert body["database"] == "ok"
    assert body["sandbox"] == "down"


def test_health_reports_database_down(client):
    app.dependency_overrides[get_db] = lambda: BrokenSession()
    app.dependency_overrides[get_sandbox] = lambda: FakeSandbox(up=True)
    app.dependency_overrides[get_llm] = lambda: FakeLLM()

    body = client.get("/api/health").json()

    assert body["status"] == "degraded"
    assert body["database"] == "down"
