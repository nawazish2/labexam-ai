from datetime import datetime, timedelta

from sqlalchemy import select

from app.api.student import MAX_SESSION_EVENTS
from app.exams import as_utc
from app.grading import grade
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
from tests.fakes import FakeSandbox, ran

CODE = "a, b = map(int, input().split())\nprint(a + b)\n"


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

    assert (view["exam_status"], view["state"], view["answers"][0]["question"]) == (
        "draft",
        "not_started",
        None,
    )
    assert view["seat"] == "A1"
    assert early.status_code == 409
    assert early.json()["detail"] == "The exam hasn't started yet."
    assert [exam["exam_id"] for exam in simran.get("/api/student/exams").json()] == [draft["id"]]


def test_students_see_their_own_variant_with_sample_tests_only(sign_in, sqlite_db, students, live):
    statements = set()
    for student in students:
        view = sign_in(student).get(f"/api/student/exams/{live['id']}")
        question = view.json()["answers"][0]["question"]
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
    # Compared as times: SQLite hands datetimes back without their time zone (UTC)
    assert as_utc(datetime.fromisoformat(saved.json()["deadline"])) == as_utc(
        datetime.fromisoformat(started["deadline"])
    )
    # After a refresh the page gets the code back
    view = simran.get(path).json()
    assert (view["answers"][0]["language"], view["answers"][0]["code"]) == ("python", CODE)
    assert session_of(sqlite_db, students[0]).saved_at is not None


def test_only_the_exams_languages_are_allowed(simran, live):
    path = f"/api/student/exams/{live['id']}"
    simran.post(f"{path}/start")

    response = simran.put(f"{path}/code", json={"language": "java", "code": "class A {}"})

    assert response.status_code == 422
    assert response.json()["detail"] == "Q1 can be answered only in: cpp, python."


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
    assert session.answers[0].submission.source == CODE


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


def test_integrity_events_stop_after_exam_ends_and_respect_session_cap(
    simran, sqlite_db, students, live
):
    path = f"/api/student/exams/{live['id']}"
    simran.post(f"{path}/start")
    session = session_of(sqlite_db, students[0])
    session.state = SessionState.viva
    sqlite_db.commit()

    # Events are still accepted while in an active viva
    event = {"kind": "focus_lost", "at": "2026-11-11T10:10:00Z"}
    assert simran.post(f"{path}/events", json={"events": [event]}).status_code == 204

    # Capped per session
    sqlite_db.add_all(
        IntegrityEvent(
            session_id=session.id,
            kind="focus_lost",
            happened_at=utcnow(),
        )
        for _ in range(MAX_SESSION_EVENTS - 2)
    )
    sqlite_db.commit()
    assert simran.post(f"{path}/events", json={"events": [event, event, event]}).status_code == 204
    total = sqlite_db.query(IntegrityEvent).filter_by(session_id=session.id).count()
    assert total == MAX_SESSION_EVENTS

    # Refused once the viva is finished / scored
    session.viva_finished_at = utcnow()
    sqlite_db.commit()
    ended = simran.post(f"{path}/events", json={"events": [event]})
    assert ended.status_code == 409
    assert ended.json()["detail"] == "The exam is over."


def test_practice_runs_use_the_sample_tests_only(sign_in, simran, sqlite_db, students, live):
    path = f"/api/student/exams/{live['id']}"
    simran.post(f"{path}/start")

    queued = simran.post(f"{path}/runs", json={"language": "python", "code": CODE})
    busy = simran.post(f"{path}/runs", json={"language": "python", "code": CODE})
    grade(sqlite_db, queued.json()["id"], FakeSandbox(lambda stdin: ran("7\n")))
    run = simran.get(f"{path}/runs/{queued.json()['id']}")

    assert queued.status_code == 202
    assert queued.json()["saved_at"] is not None
    # SQLite drops timezone information on reload; compare the UTC instants.
    queued_at = as_utc(datetime.fromisoformat(queued.json()["saved_at"]))
    stored_at = as_utc(datetime.fromisoformat(simran.get(path).json()["saved_at"]))
    assert queued_at == stored_at
    assert busy.status_code == 429
    assert run.json()["status"] == "graded"
    [result] = run.json()["results"]
    assert result["output"] == "7\n"
    assert (run.json()["passed"], run.json()["total"]) == (0, 1)
    assert not any(hidden in run.text for hidden in hidden_inputs(sqlite_db))
    # Running also saves the code
    assert session_of(sqlite_db, students[0]).answers[0].code == CODE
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
    assert view["answers"][0]["result"] == {"status": "queued", "passed": None, "total": None}
    answer = sqlite_db.scalar(select(Submission).where(Submission.kind == SubmissionKind.answer))
    grade(sqlite_db, answer.id, FakeSandbox())
    graded = simran.get(path).json()["answers"][0]["result"]
    assert graded == {"status": "graded", "passed": 2, "total": 2}
    # There is no second try
    again = simran.post(f"{path}/submit", json={"language": "python", "code": "print(0)"})
    assert again.status_code == 409
    assert again.json()["detail"] == "You have already handed in."
    assert simran.put(f"{path}/code", json={"language": "python", "code": ""}).status_code == 409


def test_handing_in_nothing(simran, sqlite_db, live):
    path = f"/api/student/exams/{live['id']}"
    simran.post(f"{path}/start")

    view = simran.post(f"{path}/submit", json={"language": "python", "code": " \n"}).json()

    assert (view["state"], view["answers"][0]["result"]) == (
        "scored",
        None,
    )  # nothing to ask a viva on
