from datetime import timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.auth import SESSION_COOKIE
from app.db import get_db
from app.grading import grade
from app.main import app
from app.models import (
    ExamSession,
    IntegrityEvent,
    Role,
    SessionState,
    Submission,
    SubmissionKind,
    TestCase,
    User,
    utcnow,
)
from app.security import create_token
from tests.fakes import FakeSandbox, ran

CODE = "a, b = map(int, input().split())\nprint(a + b)\n"


@pytest.fixture
def draft(as_teacher, pool_problem, students) -> dict:
    exam = as_teacher.post(
        "/api/exams",
        json={
            "title": "DS Lab: Practical Exam 1",
            "problem_id": pool_problem.id,
            "duration_minutes": 90,
            "languages": ["cpp", "python"],
            "rows": 2,
            "cols": 2,
        },
    ).json()
    plan = {"students": [{"roll_no": student.roll_no} for student in students]}
    assert as_teacher.put(f"/api/exams/{exam['id']}/seats", json=plan).status_code == 200
    return exam


@pytest.fixture
def live(as_teacher, draft) -> dict:
    assert as_teacher.post(f"/api/exams/{draft['id']}/start").status_code == 200
    return draft


@pytest.fixture
def sign_in(sqlite_db):
    app.dependency_overrides[get_db] = lambda: sqlite_db

    def client_for(user) -> TestClient:
        client = TestClient(app)
        client.cookies.set(SESSION_COOKIE, create_token(user.id))
        return client

    return client_for


@pytest.fixture
def simran(sign_in, students) -> TestClient:
    return sign_in(students[0])


def session_of(db, student) -> ExamSession:
    db.expire_all()
    return db.scalar(select(ExamSession).where(ExamSession.student_id == student.id))


def hidden_inputs(db) -> list[str]:
    """As they would appear in a JSON response, which has no other spaces."""
    inputs = db.scalars(select(TestCase.input).where(TestCase.sample.is_(False))).all()
    return [text.strip() for text in inputs]


def test_the_question_stays_hidden_until_the_exam_starts(simran, draft):
    path = f"/api/student/exams/{draft['id']}"

    view = simran.get(path).json()
    early = simran.post(f"{path}/start")

    assert (view["exam_status"], view["state"], view["question"]) == ("draft", "not_started", None)
    assert view["seat"] == "A1"
    assert early.status_code == 409
    assert early.json()["detail"] == "The exam hasn't started yet."
    assert [exam["exam_id"] for exam in simran.get("/api/student/exams").json()] == [draft["id"]]


def test_students_see_their_own_variant_with_sample_tests_only(sign_in, sqlite_db, students, live):
    statements = set()
    for student in students:
        view = sign_in(student).get(f"/api/student/exams/{live['id']}")
        question = view.json()["question"]
        statements.add(question["statement"])
        assert len(question["samples"]) == 1
        assert question["time_limit_ms"] == 2000
        assert not any(hidden in view.text for hidden in hidden_inputs(sqlite_db))
    assert len(statements) == 4  # neighbours in a 2 by 2 room all differ


def test_a_student_not_seated_in_an_exam_gets_404(sign_in, sqlite_db, draft, teacher):
    outsider = User(
        name="Outsider", email="o@c.edu", roll_no="2323599", role=Role.student, password_hash="!"
    )
    sqlite_db.add(outsider)
    sqlite_db.commit()

    response = sign_in(outsider).get(f"/api/student/exams/{draft['id']}")

    assert response.status_code == 404
    assert sign_in(teacher).get(f"/api/student/exams/{draft['id']}").status_code == 403


def test_starting_then_autosaving(simran, sqlite_db, students, live):
    path = f"/api/student/exams/{live['id']}"
    assert simran.put(f"{path}/code", json={"language": "python", "code": "x"}).status_code == 409

    started = simran.post(f"{path}/start").json()
    again = simran.post(f"{path}/start")
    saved = simran.put(f"{path}/code", json={"language": "python", "code": CODE})

    assert started["state"] == "coding"
    assert again.status_code == 200
    assert saved.status_code == 200
    assert saved.json()["deadline"] == started["deadline"]
    # After a refresh the page gets the code back
    view = simran.get(path).json()
    assert (view["language"], view["code"]) == ("python", CODE)
    assert session_of(sqlite_db, students[0]).saved_at is not None


def test_only_the_exams_languages_are_allowed(simran, live):
    path = f"/api/student/exams/{live['id']}"
    simran.post(f"{path}/start")

    response = simran.put(f"{path}/code", json={"language": "java", "code": "class A {}"})

    assert response.status_code == 422
    assert response.json()["detail"] == "This exam allows only: cpp, python."


def test_time_up_hands_in_the_last_autosave(simran, sqlite_db, students, live):
    path = f"/api/student/exams/{live['id']}"
    simran.post(f"{path}/start")
    simran.put(f"{path}/code", json={"language": "python", "code": CODE})
    session = session_of(sqlite_db, students[0])
    session.deadline = utcnow() - timedelta(seconds=20)
    sqlite_db.commit()

    late = simran.put(f"{path}/code", json={"language": "python", "code": "too late"})

    assert late.status_code == 409
    assert late.json()["detail"] == "Time is up. Your last saved code was handed in."
    session = session_of(sqlite_db, students[0])
    assert (session.state, session.auto_submitted) == (SessionState.submitted, True)
    assert session.submission.source == CODE


def test_an_autosave_just_after_the_deadline_still_counts(simran, sqlite_db, students, live):
    path = f"/api/student/exams/{live['id']}"
    simran.post(f"{path}/start")
    session = session_of(sqlite_db, students[0])
    session.deadline = utcnow() - timedelta(seconds=5)
    sqlite_db.commit()

    response = simran.put(f"{path}/code", json={"language": "python", "code": CODE})

    assert response.status_code == 200


def test_integrity_events_are_recorded(simran, sqlite_db, live):
    path = f"/api/student/exams/{live['id']}"
    events = {
        "events": [
            {"kind": "focus_lost", "at": "2026-11-11T10:05:00Z"},
            {"kind": "paste", "at": "2026-11-11T10:06:00Z", "chars": 312},
        ]
    }
    assert simran.post(f"{path}/events", json=events).status_code == 409  # not started
    simran.post(f"{path}/start")

    response = simran.post(f"{path}/events", json=events)
    bad = simran.post(f"{path}/events", json={"events": [{"kind": "hacked", "at": "now"}]})

    assert response.status_code == 204
    assert bad.status_code == 422
    stored = sqlite_db.scalars(select(IntegrityEvent).order_by(IntegrityEvent.id)).all()
    assert [(event.kind, event.chars) for event in stored] == [("focus_lost", None), ("paste", 312)]


def test_practice_runs_use_the_sample_tests_only(sign_in, simran, sqlite_db, students, live):
    path = f"/api/student/exams/{live['id']}"
    simran.post(f"{path}/start")

    queued = simran.post(f"{path}/runs", json={"language": "python", "code": CODE})
    busy = simran.post(f"{path}/runs", json={"language": "python", "code": CODE})
    grade(sqlite_db, queued.json()["id"], FakeSandbox(lambda stdin: ran("7\n")))
    run = simran.get(f"{path}/runs/{queued.json()['id']}")

    assert queued.status_code == 202
    assert busy.status_code == 429
    assert run.json()["status"] == "graded"
    [result] = run.json()["results"]
    assert result["output"] == "7\n"
    assert (run.json()["passed"], run.json()["total"]) == (0, 1)
    assert not any(hidden in run.text for hidden in hidden_inputs(sqlite_db))
    # Running also saves the code
    assert session_of(sqlite_db, students[0]).code == CODE
    # Nobody else can read the run
    other = sign_in(students[1])
    other.post(f"{path}/start")
    assert other.get(f"{path}/runs/{queued.json()['id']}").status_code == 404


def test_handing_in_queues_grading_on_the_hidden_tests(simran, sqlite_db, students, live):
    path = f"/api/student/exams/{live['id']}"
    simran.post(f"{path}/start")

    response = simran.post(f"{path}/submit", json={"language": "python", "code": CODE})

    assert response.status_code == 200
    view = response.json()
    assert view["state"] == "submitted"
    assert view["auto_submitted"] is False
    assert view["result"] == {"status": "queued", "passed": None, "total": None}
    answer = sqlite_db.scalar(select(Submission).where(Submission.kind == SubmissionKind.answer))
    grade(sqlite_db, answer.id, FakeSandbox())
    assert simran.get(path).json()["result"] == {"status": "graded", "passed": 2, "total": 2}
    # There is no second try
    again = simran.post(f"{path}/submit", json={"language": "python", "code": "print(0)"})
    assert again.status_code == 409
    assert again.json()["detail"] == "You have already handed in."
    assert simran.put(f"{path}/code", json={"language": "python", "code": ""}).status_code == 409


def test_handing_in_nothing(simran, sqlite_db, live):
    path = f"/api/student/exams/{live['id']}"
    simran.post(f"{path}/start")

    view = simran.post(f"{path}/submit", json={"language": "python", "code": " \n"}).json()

    assert (view["state"], view["result"]) == ("submitted", None)
