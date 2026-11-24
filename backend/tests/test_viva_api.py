from datetime import datetime, timedelta

from app import viva
from app.models import ScoreChange, utcnow
from tests.fakes import FakeLLM, FakeSandbox, viva_questions

CODE = "a, b = map(int, input().split())\nprint(a + b)\n"


def when(text: str) -> datetime:
    return datetime.fromisoformat(text)


def review_path(live, session) -> str:
    return f"/api/exams/{live['id']}/sessions/{session.id}"


def test_the_student_waits_then_answers(sqlite_db, simran, exam_path, handed_in):
    assert simran.get(f"{exam_path}/viva").json()["state"] == "waiting"
    viva.write_questions(sqlite_db, handed_in.id, FakeSandbox(), FakeLLM(viva_questions()))

    response = simran.get(f"{exam_path}/viva")

    body = response.json()
    assert body["state"] == "answering"
    assert [q["kind"] for q in body["questions"]] == ["explain", "modify", "predict"]
    assert body["questions"][2]["input"] == "7 8\n"
    # Neither what a good answer covers nor the real output reaches the student
    assert "expected" not in body["questions"][0]
    assert "Both numbers come on one line" not in response.text
    assert all("15" not in str(value) for q in body["questions"] for value in q.values())
    # The clock is the server's: two minutes a question from when the questions appeared
    assert when(body["deadline"]) - when(body["now"]) <= timedelta(minutes=6)


def test_answering_and_finishing(sqlite_db, simran, exam_path, answering):
    first = answering.viva[0].id

    saved = simran.put(f"{exam_path}/viva/{first}", json={"answer": "To split the line"})
    again = simran.put(f"{exam_path}/viva/{first}", json={"answer": "To read two numbers"})
    done = simran.post(f"{exam_path}/viva/finish")

    assert saved.status_code == again.status_code == 200
    assert again.json()["questions"][0]["answer"] == "To read two numbers"
    assert done.json()["state"] == "done" and done.json()["finished_at"]
    late = simran.put(f"{exam_path}/viva/{first}", json={"answer": "changed"})
    assert (late.status_code, late.json()["detail"]) == (409, "Your viva is over.")
    assert simran.post(f"{exam_path}/viva/finish").status_code == 409
    assert simran.put(f"{exam_path}/viva/999", json={"answer": "x"}).status_code == 409


def test_answers_before_the_questions_are_refused(simran, exam_path, handed_in):
    response = simran.put(f"{exam_path}/viva/1", json={"answer": "x"})

    assert (response.status_code, response.json()["detail"]) == (
        409,
        "Your viva hasn't started.",
    )


def test_a_slow_model_means_fallback_questions(sqlite_db, simran, exam_path, handed_in):
    handed_in.submitted_at = utcnow() - viva.WAIT - timedelta(seconds=1)
    sqlite_db.commit()

    body = simran.get(f"{exam_path}/viva").json()

    assert body["state"] == "answering"
    assert [q["kind"] for q in body["questions"]] == ["fallback", "fallback", "predict"]


def test_the_teacher_reviews_overrides_and_signs_off(
    as_teacher, sqlite_db, simran, exam_path, live, scored
):
    path = review_path(live, scored)
    review = as_teacher.get(f"{path}/viva").json()
    assert [q["score"] for q in review["questions"]] == [2, 1, 2]
    assert review["questions"][2]["expected"] == "15\n"
    assert review["marks"] == {
        "tests": 10,
        "viva": 8.33,
        "total": 18.33,
        "out_of": 20,
        "final": None,
    }

    modify = review["questions"][1]["id"]
    assert (
        as_teacher.put(f"{path}/viva/{modify}", json={"score": 2, "reason": ""}).status_code == 422
    )
    changed = as_teacher.put(
        f"{path}/viva/{modify}", json={"score": 2, "reason": "Said it clearly when asked again"}
    ).json()
    tests = as_teacher.put(
        f"{path}/tests",
        json={"answer_id": scored.answers[0].id, "marks": 8, "reason": "Hard-coded one case"},
    )
    signed = as_teacher.post(f"{path}/finalise", json={"reason": "Checked"}).json()

    assert changed["questions"][1]["scored_by"] == "teacher"
    assert tests.json()["marks"]["tests"] == 8
    assert signed["state"] == "finalised"
    assert signed["marks"]["final"] == 18
    assert [(c["what"], c["old"], c["new"], c["changed_by"]) for c in signed["changes"]] == [
        ("viva", 1, 2, "A. Sharma"),
        ("tests", 10, 8, "A. Sharma"),
        ("final", None, 18, "A. Sharma"),
    ]
    assert simran.get(f"{exam_path}/viva").json()["final_marks"] == 18
    # Signed off: nothing changes until it is reopened, which is logged too
    assert (
        as_teacher.put(
            f"{path}/tests", json={"answer_id": scored.answers[0].id, "marks": 9, "reason": "again"}
        ).status_code
        == 409
    )
    reopened = as_teacher.post(f"{path}/reopen", json={"reason": "Student appealed"}).json()
    assert (reopened["state"], reopened["marks"]["final"]) == ("scored", None)
    assert reopened["changes"][-1]["what"] == "reopened"
    assert simran.get(f"{exam_path}/viva").json()["final_marks"] is None
    assert sqlite_db.query(ScoreChange).count() == 4


def test_signing_off_needs_every_score(as_teacher, sqlite_db, simran, exam_path, live, answering):
    for question in answering.viva:
        simran.put(f"{exam_path}/viva/{question.id}", json={"answer": "something"})
    simran.post(f"{exam_path}/viva/finish")
    path = review_path(live, answering)
    assert as_teacher.post(f"{path}/finalise").status_code == 409  # not scored yet
    viva.score(sqlite_db, answering.id, FakeLLM("not json", {"score": 2, "reason": "Good."}))

    response = as_teacher.post(f"{path}/finalise")

    assert response.status_code == 409
    assert response.json()["detail"].startswith("Some marks aren't ready")
    [needs] = [q for q in as_teacher.get(f"{path}/viva").json()["questions"] if q["needs_review"]]
    as_teacher.put(f"{path}/viva/{needs['id']}", json={"score": 1, "reason": "Half right"})
    assert as_teacher.post(f"{path}/finalise").status_code == 200


def test_the_teacher_can_end_an_unfinished_viva(as_teacher, live, answering):
    path = review_path(live, answering)

    ended = as_teacher.post(f"{path}/viva/end")

    assert ended.status_code == 200 and ended.json()["finished_at"]
    assert as_teacher.post(f"{path}/viva/end").status_code == 409


def test_test_marks_must_fit_the_exam(as_teacher, live, scored):
    path = review_path(live, scored)

    too_many = as_teacher.put(
        f"{path}/tests", json={"answer_id": scored.answers[0].id, "marks": 11, "reason": "Bonus"}
    )
    cleared = as_teacher.put(
        f"{path}/tests",
        json={"answer_id": scored.answers[0].id, "marks": None, "reason": "Back to the sandbox"},
    )

    assert too_many.status_code == 422
    assert cleared.json()["marks"]["tests"] == 10


def test_the_live_view_shows_marks_and_reviews(as_teacher, live, scored):
    exam = as_teacher.get(f"/api/exams/{live['id']}").json()

    [mine] = [s for s in exam["sessions"] if s["id"] == scored.id]
    assert mine["marks"]["total"] == 18.33
    assert mine["needs_review"] == 0
    assert (exam["test_marks"], exam["viva_marks"]) == (10, 10)


def test_the_marks_split_is_set_per_exam(as_teacher, pool_problem):
    exam = as_teacher.post(
        "/api/exams",
        json={
            "title": "Exam",
            "questions": [{"problem_id": pool_problem.id, "marks": 20}],
            "duration_minutes": 60,
            "languages": ["python"],
            "viva_marks": 0,
        },
    ).json()

    assert (exam["test_marks"], exam["viva_marks"]) == (20, 0)


def test_students_cant_read_the_teachers_review(simran, live, answering):
    assert simran.get(f"{review_path(live, answering)}/viva").status_code == 403


def test_the_student_sees_marks_and_feedback_only_once_signed_off(
    as_teacher, simran, exam_path, live, scored
):
    assert simran.get(exam_path.removesuffix(f"/{live['id']}")).json()[0]["final_marks"] is None
    early = simran.get(f"{exam_path}/marks")
    assert (early.status_code, early.json()["detail"]) == (409, "Your marks aren't signed off yet.")

    as_teacher.post(f"{review_path(live, scored)}/finalise", json={"reason": "Good viva."})
    response = simran.get(f"{exam_path}/marks")

    body = response.json()
    assert (body["total"], body["out_of"], body["signed_off_by"]) == (18.33, 20, "A. Sharma")
    # The teacher's remark on signing off reaches the student
    assert body["remark"] == "Good viva."
    [question] = body["tests"]["questions"]
    assert (body["tests"]["marks"], body["tests"]["out_of"]) == (10, 10)
    assert question == {
        "position": 0,
        "title": "A + B",
        "language": "python",
        "marks": 10,
        "out_of": 10,
        "passed": question["total"],
        "total": question["total"],
        "verdicts": ["passed"] * question["total"],
        "set_by_teacher": False,
    }
    assert body["viva"]["marks"] == 8.33
    assert [(q["score"], q["feedback"]) for q in body["viva"]["questions"]] == [
        (2, "Exact."),
        (1, "Vague."),
        (2, scored.viva[2].reason),
    ]
    # What a good answer covers, and the hidden tests themselves, never reach the student
    assert "expected" not in body["viva"]["questions"][0]
    assert "Both numbers come on one line" not in response.text
    listed = simran.get(exam_path.removesuffix(f"/{live['id']}")).json()[0]
    assert (listed["final_marks"], listed["out_of"]) == (18.33, 20)
    [summary] = as_teacher.get("/api/exams").json()
    assert (summary["states"]["finalised"], summary["average"]) == (1, 18.33)


def test_a_plain_sign_off_has_no_remark(as_teacher, simran, exam_path, live, scored):
    as_teacher.post(f"{review_path(live, scored)}/finalise")
    assert simran.get(f"{exam_path}/marks").json()["remark"] is None


def test_marks_are_only_ever_your_own(sign_in, students, exam_path, scored):
    other = sign_in(students[1])

    # Another student in the same exam asks for marks and gets only their own, not ready yet
    assert other.get(f"{exam_path}/marks").status_code == 409


def test_an_answer_after_the_time_is_up_is_refused_and_the_viva_ends(
    sqlite_db, simran, exam_path, answering
):
    first = answering.viva[0].id
    assert simran.put(f"{exam_path}/viva/{first}", json={"answer": "In time"}).status_code == 200
    answering.viva_ready_at = utcnow() - timedelta(minutes=7)
    sqlite_db.commit()

    late = simran.put(f"{exam_path}/viva/{first}", json={"answer": "Too late"})

    assert late.status_code == 409
    assert late.json()["detail"].startswith("Time is up.")
    after = simran.get(f"{exam_path}/viva").json()
    assert (after["state"], after["deadline"]) == ("done", None)
    assert after["questions"][0]["answer"] == "In time"


def test_the_waiting_student_sees_their_place_in_the_queue(simran, exam_path, handed_in):
    waiting = simran.get(f"{exam_path}/viva").json()

    assert (waiting["state"], waiting["ahead"]) == ("waiting", 0)
