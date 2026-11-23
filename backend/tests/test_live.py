from datetime import datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import Session
from starlette.websockets import WebSocketDisconnect

from app.api import live as live_api
from app.db import Base, get_session_factory
from app.exams import as_utc
from app.main import app
from app.models import ExamSession, SessionState, utcnow


@pytest.fixture
def engine(tmp_path):
    """A database file rather than the usual in-memory one, so the socket's sessions get a
    connection of their own, as with Postgres. Sharing the in-memory database's single
    connection, a socket's rollback could undo a request's half-done work."""
    engine = create_engine(f"sqlite:///{tmp_path / 'live.db'}", connect_args={"timeout": 10})

    @event.listens_for(engine, "connect")
    def enforce_foreign_keys(connection, _):
        connection.execute("PRAGMA foreign_keys = ON")

    Base.metadata.create_all(engine)
    yield engine
    engine.dispose()


@pytest.fixture(autouse=True)
def quick(monkeypatch, engine):
    monkeypatch.setattr(live_api, "TICK", 0.02)
    # Its own sessions, like in the app, so a socket never shares one with a request
    app.dependency_overrides[get_session_factory] = lambda: lambda: Session(engine)


def clock_path(exam: dict) -> str:
    return f"/api/student/exams/{exam['id']}/live"


def next_message(socket, kind: str) -> dict:
    message = socket.receive_json()
    assert message["type"] == kind
    return message["data"]


def closed_with(client: TestClient, path: str, **headers) -> tuple[int, str]:
    with (
        pytest.raises(WebSocketDisconnect) as closed,
        client.websocket_connect(path, headers=headers) as socket,
    ):
        socket.receive_json()
    return closed.value.code, closed.value.reason


def test_the_clock_shows_the_start_without_a_refresh(as_teacher, draft, simran):
    with simran.websocket_connect(clock_path(draft)) as socket:
        before = next_message(socket, "clock")
        assert (before["exam_status"], before["state"]) == ("draft", "not_started")
        assert before["started_at"] is None and before["deadline"] is None

        as_teacher.post(f"/api/exams/{draft['id']}/start")

        after = next_message(socket, "clock")
        assert after["exam_status"] == "live"
        assert after["started_at"] is not None
        deadline = as_utc(datetime.fromisoformat(after["deadline"]))
        now = as_utc(datetime.fromisoformat(after["now"]))
        assert timedelta(minutes=89) < deadline - now <= timedelta(minutes=90)


def test_extra_time_reaches_the_student(as_teacher, live, simran):
    with simran.websocket_connect(clock_path(live)) as socket:
        first = next_message(socket, "clock")["deadline"]

        as_teacher.post(f"/api/exams/{live['id']}/extend", json={"minutes": 10})

        assert next_message(socket, "clock")["deadline"] > first


def test_the_server_hands_in_when_time_runs_out(sqlite_db, live, simran, exam_path, students):
    simran.post(f"{exam_path}/start")
    simran.put(f"{exam_path}/code", json={"language": "python", "code": "print(1)\n"})
    session = sqlite_db.query(ExamSession).filter_by(student_id=students[0].id).one()
    session.deadline = utcnow() - timedelta(minutes=1)
    sqlite_db.commit()

    with simran.websocket_connect(clock_path(live)) as socket:
        clock = next_message(socket, "clock")

    assert clock["state"] == SessionState.submitted
    assert clock["auto_submitted"] is True
    assert clock["results"][0]["status"] == "queued"


def test_a_quiet_clock_still_beats(monkeypatch, live, simran):
    monkeypatch.setattr(live_api, "HEARTBEAT", 0)
    with simran.websocket_connect(clock_path(live)) as socket:
        first, second = next_message(socket, "clock"), next_message(socket, "clock")

    assert {**first, "now": None} == {**second, "now": None}
    assert second["now"] >= first["now"]


def test_the_teacher_sees_students_start(as_teacher, live, simran, exam_path):
    with as_teacher.websocket_connect(f"/api/exams/{live['id']}/live") as socket:
        before = next_message(socket, "exam")
        assert [s["state"] for s in before["sessions"]] == ["not_started"] * 4

        simran.post(f"{exam_path}/start")

        after = next_message(socket, "exam")
        assert [s["state"] for s in after["sessions"]].count("coding") == 1


def test_who_may_listen(client, sign_in, as_teacher, live, students, teacher):
    path = clock_path(live)

    assert closed_with(TestClient(app), path) == (4401, "Please sign in.")
    assert closed_with(as_teacher, path) == (4403, "Only students can use this.")
    assert closed_with(sign_in(students[0]), f"/api/exams/{live['id']}/live")[0] == 4403
    assert closed_with(as_teacher, "/api/exams/999/live") == (4404, "There is no such exam.")


def test_a_student_not_seated_is_turned_away(sqlite_db, sign_in, live, students):
    sqlite_db.query(ExamSession).filter_by(student_id=students[3].id).delete()
    sqlite_db.commit()

    assert closed_with(sign_in(students[3]), clock_path(live))[0] == 4404


def test_another_site_cannot_use_the_students_cookie(live, simran):
    code, _ = closed_with(simran, clock_path(live), origin="http://evil.example")

    assert code == 4403
    with simran.websocket_connect(clock_path(live), headers={"origin": "http://testserver"}) as ok:
        assert next_message(ok, "clock")["exam_status"] == "live"
