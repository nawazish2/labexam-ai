from datetime import datetime, timedelta

import pytest

from app.auth import SESSION_COOKIE
from app.exams import as_utc
from app.grading import grade, submit
from app.models import Exam, IntegrityEvent, SessionState, SubmissionKind, utcnow
from app.security import create_token
from tests.fakes import FakeSandbox


def when(text: str) -> datetime:
    return as_utc(datetime.fromisoformat(text))


def exam_body(problem_id: int, **changes) -> dict:
    return {
        "title": " DS Lab: Practical Exam 1 ",
        "questions": [{"problem_id": problem_id}],
        "duration_minutes": 90,
        "languages": ["cpp", "python", "cpp"],
        "rows": 3,
        "cols": 4,
        **changes,
    }


@pytest.fixture
def exam(as_teacher, pool_problem) -> dict:
    response = as_teacher.post("/api/exams", json=exam_body(pool_problem.id))
    assert response.status_code == 201, response.text
    return response.json()


def seat(api, exam: dict, students: list[dict]):
    return api.put(f"/api/exams/{exam['id']}/seats", json={"students": students})


def seated(api, exam: dict, students) -> dict:
    response = seat(api, exam, [{"roll_no": student.roll_no} for student in students])
    assert response.status_code == 200, response.text
    return response.json()


def test_creating_an_exam(exam, pool_problem):
    assert exam["title"] == "DS Lab: Practical Exam 1"
    assert [(q["position"], q["problem_title"], q["marks"]) for q in exam["questions"]] == [
        (0, "A + B", 10)
    ]
    assert exam["languages"] == ["cpp", "python"]
    assert (exam["status"], exam["started_at"], exam["sessions"]) == ("draft", None, [])


def test_an_exam_needs_a_real_problem(as_teacher):
    response = as_teacher.post("/api/exams", json=exam_body(999))

    assert response.status_code == 404


def test_seating_fills_the_free_seats_row_by_row(as_teacher, exam, students):
    plan = [
        {"roll_no": "2323501", "seat": "b2"},
        {"roll_no": "2323502"},
        {"roll_no": " 2323503 "},
        {"roll_no": "2323504", "seat": "A1"},
    ]

    response = seat(as_teacher, exam, plan)

    assert response.status_code == 200, response.text
    sessions = {session["roll_no"]: session for session in response.json()["sessions"]}
    assert {roll: session["seat"] for roll, session in sessions.items()} == {
        "2323501": "B2",
        "2323502": "A2",
        "2323503": "A3",
        "2323504": "A1",
    }
    assert {session["state"] for session in sessions.values()} == {"not_started"}
    # The four seats in A1, A2, B2 and A3 are neighbours of each other in some direction
    assert len({session["answers"][0]["variant_id"] for session in sessions.values()}) == 4


def test_seating_again_replaces_the_plan(as_teacher, exam, students):
    seated(as_teacher, exam, students)

    again = seated(as_teacher, exam, students[:2])

    assert [session["roll_no"] for session in again["sessions"]] == ["2323501", "2323502"]


@pytest.mark.parametrize(
    ("plan", "message"),
    [
        ([{"roll_no": "2323501"}, {"roll_no": "2323501"}], "Listed more than once: 2323501."),
        ([{"roll_no": "9999999"}], "No student has the roll number 9999999."),
        ([{"roll_no": "2323501", "seat": "middle"}], '"middle" isn\'t a seat.'),
        (
            [{"roll_no": "2323501", "seat": "D1"}],
            "Seat D1 isn't in this lab, which has rows A to C, seats 1 to 4.",
        ),
        (
            [{"roll_no": "2323501", "seat": "A0"}],
            "Seat A0 isn't in this lab",
        ),
        (
            [{"roll_no": "2323501", "seat": "A1"}, {"roll_no": "2323502", "seat": "a1"}],
            "Seat A1 is given to both 2323501 and 2323502.",
        ),
    ],
)
def test_seat_plans_that_cant_work(as_teacher, exam, students, plan, message):
    response = seat(as_teacher, exam, plan)

    assert response.status_code == 422
    assert message in response.json()["detail"]


def test_teachers_cant_be_seated(as_teacher, exam, students, teacher):
    response = seat(as_teacher, exam, [{"roll_no": "2323501"}, {"roll_no": "A. Sharma"}])

    assert response.status_code == 422


def test_more_students_than_seats(as_teacher, pool_problem, students):
    exam = as_teacher.post("/api/exams", json=exam_body(pool_problem.id, rows=1, cols=3)).json()

    response = seat(as_teacher, exam, [{"roll_no": s.roll_no} for s in students])

    assert response.status_code == 422
    assert response.json()["detail"] == "There are more students than seats (3)."


def test_seating_needs_a_checked_solution(as_teacher, sqlite_db, teacher, pool_problem, students):
    for variant in pool_problem.variants:
        variant.tests[0].expected_output = "changed\n"
        check = submit(sqlite_db, variant, teacher, SubmissionKind.solution_check, "python", "x")
        sqlite_db.commit()
        grade(sqlite_db, check.id, FakeSandbox())
    exam = as_teacher.post("/api/exams", json=exam_body(pool_problem.id)).json()

    response = seat(as_teacher, exam, [{"roll_no": "2323501"}])

    assert response.status_code == 409
    assert response.json()["detail"].startswith("No approved version of Q1 (A + B) has passed")


def test_starting_gives_everyone_the_same_deadline(as_teacher, exam, students):
    assert as_teacher.post(f"/api/exams/{exam['id']}/start").status_code == 409  # nobody seated
    seated(as_teacher, exam, students)

    started = as_teacher.post(f"/api/exams/{exam['id']}/start").json()

    assert started["status"] == "live"
    assert started["ends_at"] is not None
    assert {session["deadline"] for session in started["sessions"]} == {started["ends_at"]}
    # Nothing about the exam can change once it has started
    path = f"/api/exams/{exam['id']}"
    assert as_teacher.post(f"{path}/start").status_code == 409
    assert (
        as_teacher.put(path, json=exam_body(exam["questions"][0]["problem_id"])).status_code == 409
    )
    assert seat(as_teacher, exam, [{"roll_no": "2323501"}]).status_code == 409
    assert as_teacher.delete(path).status_code == 409


def test_extra_time_for_everyone_or_one_student(as_teacher, exam, students):
    seated(as_teacher, exam, students)
    started = as_teacher.post(f"/api/exams/{exam['id']}/start").json()
    first = started["sessions"][0]

    everyone = as_teacher.post(f"/api/exams/{exam['id']}/extend", json={"minutes": 10}).json()
    one = as_teacher.post(
        f"/api/exams/{exam['id']}/sessions/{first['id']}/extend", json={"minutes": 5}
    ).json()

    assert when(everyone["ends_at"]) == when(started["ends_at"]) + timedelta(minutes=10)
    deadlines = [when(session["deadline"]) for session in one["sessions"]]
    assert deadlines[0] == deadlines[1] + timedelta(minutes=5)
    assert deadlines[1] == deadlines[2] == when(everyone["ends_at"])


def test_ending_the_exam_now(as_teacher, exam, students):
    seated(as_teacher, exam, students)
    assert as_teacher.post(f"/api/exams/{exam['id']}/end").status_code == 409  # not started
    as_teacher.post(f"/api/exams/{exam['id']}/start")

    ended = as_teacher.post(f"/api/exams/{exam['id']}/end").json()

    assert ended["status"] == "ended"
    assert as_teacher.post(f"/api/exams/{exam['id']}/end").status_code == 409


def test_editing_and_deleting_a_draft(as_teacher, exam, students):
    seated(as_teacher, exam, students)
    path = f"/api/exams/{exam['id']}"

    smaller = as_teacher.put(path, json=exam_body(exam["questions"][0]["problem_id"], cols=3))
    edited = as_teacher.put(
        path, json=exam_body(exam["questions"][0]["problem_id"], title="Retest", cols=5)
    )

    assert smaller.status_code == 409  # the four students sit in A1 to A4
    assert (
        smaller.json()["detail"] == "Seat A4 is outside the new grid. Change the seat plan first."
    )
    assert (edited.status_code, edited.json()["title"], edited.json()["cols"]) == (200, "Retest", 5)
    assert as_teacher.delete(path).status_code == 204
    assert as_teacher.get(path).status_code == 404


def test_the_live_view_shows_hints_and_answers(as_teacher, sqlite_db, exam, students):
    seated(as_teacher, exam, students)
    as_teacher.post(f"/api/exams/{exam['id']}/start")
    session = sqlite_db.get(Exam, exam["id"]).sessions[0]
    session.state = SessionState.coding
    now = utcnow()
    sqlite_db.add_all(
        [
            IntegrityEvent(session_id=session.id, kind="focus_lost", happened_at=now),
            IntegrityEvent(session_id=session.id, kind="focus_back", happened_at=now),
            IntegrityEvent(session_id=session.id, kind="focus_lost", happened_at=now),
            IntegrityEvent(session_id=session.id, kind="paste", chars=420, happened_at=now),
        ]
    )
    sqlite_db.commit()

    live = as_teacher.get(f"/api/exams/{exam['id']}").json()
    detail = as_teacher.get(f"/api/exams/{exam['id']}/sessions/{session.id}").json()

    first = live["sessions"][0]
    assert (first["state"], first["focus_lost"], first["pastes"]) == ("coding", 2, 1)
    assert live["sessions"][1]["focus_lost"] == 0
    assert [event["kind"] for event in detail["events"]] == [
        "focus_lost",
        "focus_back",
        "focus_lost",
        "paste",
    ]
    assert detail["events"][3]["chars"] == 420


def test_listing_exams(as_teacher, exam, students, sqlite_db):
    seated(as_teacher, exam, students)
    stored = sqlite_db.get(Exam, exam["id"])
    stored.started_at = utcnow() - timedelta(hours=3)
    stored.ends_at = utcnow() - timedelta(hours=1)
    sqlite_db.commit()

    [summary] = as_teacher.get("/api/exams").json()

    assert (summary["title"], summary["students"], summary["status"]) == (
        "DS Lab: Practical Exam 1",
        4,
        "ended",
    )
    assert summary["states"] == {"not_started": 4}
    assert (summary["needs_review"], summary["average"]) == (0, None)
    assert summary["variants"] == len({a.variant_id for s in stored.sessions for a in s.answers})


def test_a_problem_in_an_exam_is_locked(as_teacher, exam, students, pool_problem):
    problem_path = f"/api/problems/{pool_problem.id}"
    assert as_teacher.delete(problem_path).status_code == 409
    [listed] = [p for p in as_teacher.get("/api/problems").json() if p["id"] == pool_problem.id]
    assert listed["exams"] == 1

    seated(as_teacher, exam, students)
    as_teacher.post(f"/api/exams/{exam['id']}/start")
    body = {
        "title": "A + B",
        "statement": "Changed mid-exam",
        "solution": "print(1)",
        "solution_language": "python",
        "tests": [{"input": "", "expected_output": "1"}],
    }

    response = as_teacher.put(problem_path, json=body)

    assert response.status_code == 409
    assert "an exam that has started" in response.json()["detail"]


def test_students_cant_use_the_teachers_exam_routes(client, exam, students):
    client.cookies.set(SESSION_COOKIE, create_token(students[0].id))

    assert client.get("/api/exams").status_code == 403
    assert client.get(f"/api/exams/{exam['id']}").status_code == 403


def test_an_exam_wont_start_with_a_variant_that_stopped_passing(
    as_teacher, sqlite_db, teacher, exam, students, pool_problem
):
    plan = seated(as_teacher, exam, students)
    number = plan["sessions"][0]["answers"][0]["variant_number"]
    broken = pool_problem.variants[number]
    broken.tests[1].expected_output = "wrong\n"
    check = submit(sqlite_db, broken, teacher, SubmissionKind.solution_check, "python", "x")
    sqlite_db.commit()
    grade(sqlite_db, check.id, FakeSandbox())

    response = as_teacher.post(f"/api/exams/{exam['id']}/start")

    assert response.status_code == 409
    assert response.json()["detail"].startswith(f"The solution of Q1 V{number} no longer passes")
