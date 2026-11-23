import pytest
from sqlalchemy import select

from app import exams, variants
from app.grading import grade
from app.jobs import fail
from app.models import Job, JobKind, Problem, Submission, Variant
from tests.fakes import THREE, FakeLLM, FakeSandbox, ran, variant_answer
from tests.test_problems import create, run_check


def variant_body(**changes) -> dict:
    return {
        "title": " Sum of three ",
        "statement": "Read three integers and print their sum.",
        "solution": THREE,
        "solution_language": "python",
        "tests": [
            {"input": "1 2 3\n", "expected_output": "6\n", "sample": True},
            {"input": "0 0 0\n", "expected_output": "0\n"},
        ],
        **changes,
    }


@pytest.fixture
def problem(as_teacher, sqlite_db) -> dict:
    """A + B through the API, its solution check passed."""
    problem = create(as_teacher)
    run_check(sqlite_db, problem)
    return problem


def path(problem: dict, rest: str = "") -> str:
    return f"/api/problems/{problem['id']}{rest}"


def add_variant(api, problem: dict, **changes) -> dict:
    response = api.post(path(problem, "/variants"), json=variant_body(**changes))
    assert response.status_code == 201, response.text
    return response.json()["variants"][-1]


def checked(db, variant: dict) -> None:
    check = db.scalar(
        select(Submission)
        .where(Submission.variant_id == variant["id"])
        .order_by(Submission.id.desc())
    )
    grade(db, check.id, FakeSandbox())


def test_asking_for_variants_queues_one_job_each(as_teacher, sqlite_db, problem):
    response = as_teacher.post(path(problem, "/variants/generate"), json={"count": 3})

    assert response.status_code == 202, response.text
    assert response.json() == {"queued": 3, "running": 0, "failed": [], "attempts": []}
    queued = sqlite_db.scalars(select(Job).where(Job.kind == JobKind.generate_variant)).all()
    assert [job.subject_id for job in queued] == [problem["id"]] * 3


def test_variants_need_an_original_that_passes(as_teacher, sqlite_db):
    waiting = create(as_teacher)
    broken = create(as_teacher, title="Broken")
    run_check(sqlite_db, broken, FakeSandbox(lambda stdin: ran("0\n")))

    for unchecked, message in ((waiting, "Wait for"), (broken, "Fix the problem first")):
        response = as_teacher.post(path(unchecked, "/variants/generate"), json={"count": 1})
        assert response.status_code == 409
        assert message in response.json()["detail"]


def test_a_problem_has_at_most_thirty_variants(as_teacher, problem):
    generate = path(problem, "/variants/generate")
    assert as_teacher.post(generate, json={"count": 16}).status_code == 422
    assert as_teacher.post(generate, json={"count": 15}).status_code == 202
    add_variant(as_teacher, problem)

    response = as_teacher.post(generate, json={"count": 15})

    assert response.status_code == 409
    assert "so 14 more can be asked for" in response.json()["detail"]


def test_following_the_generation(as_teacher, sqlite_db, problem):
    as_teacher.post(path(problem, "/variants/generate"), json={"count": 2})
    first, second = sqlite_db.scalars(select(Job).order_by(Job.id)).all()[-2:]
    llm = FakeLLM("nonsense", variant_answer())
    variants.generate(sqlite_db, problem["id"], FakeSandbox(), llm)
    first.attempts = 1
    fail(sqlite_db, first, "No usable variant after 3 tries.", retry=False)

    progress = as_teacher.get(path(problem, "/generation")).json()

    assert (progress["queued"], progress["running"]) == (1, 0)
    assert [job["error"] for job in progress["failed"]] == ["No usable variant after 3 tries."]
    newest, oldest = progress["attempts"]
    assert (oldest["accepted"], oldest["reason"]) == (False, "the answer wasn't a JSON object")
    assert newest["accepted"] and newest["variant_id"] is not None
    assert newest["tokens"] > 0


def test_generated_variants_show_up_waiting_for_approval(as_teacher, sqlite_db, problem):
    variants.generate(sqlite_db, problem["id"], FakeSandbox(), FakeLLM(variant_answer()))

    shown = as_teacher.get(path(problem)).json()["variants"][1]
    [summary] = as_teacher.get("/api/problems").json()

    assert (shown["title"], shown["approved"], shown["check"]["status"]) == (
        "Sum of three",
        False,
        "checking",
    )
    assert shown["size"]["complexity"] == 1
    assert (summary["variants"], summary["pool"], summary["waiting"]) == (1, 1, 1)


def test_a_teachers_own_variant_is_approved_and_checked(as_teacher, sqlite_db, problem):
    added = add_variant(as_teacher, problem)

    assert (added["number"], added["title"], added["approved"]) == (1, "Sum of three", True)
    assert added["check"]["status"] == "checking"
    checked(sqlite_db, added)
    stored = sqlite_db.get(Problem, problem["id"])
    assert [v.number for v in exams.variant_pool(sqlite_db, stored)] == [0, 1]


def test_only_approved_variants_go_to_students(as_teacher, sqlite_db, problem):
    added = add_variant(as_teacher, problem)
    checked(sqlite_db, added)

    response = as_teacher.patch(path(problem, f"/variants/{added['id']}"), json={"approved": False})

    assert response.status_code == 200
    assert response.json()["variants"][1]["approved"] is False
    stored = sqlite_db.get(Problem, problem["id"])
    assert [v.number for v in exams.variant_pool(sqlite_db, stored)] == [0]


def test_editing_a_variant_checks_it_again(as_teacher, sqlite_db, problem):
    added = add_variant(as_teacher, problem)
    checked(sqlite_db, added)

    response = as_teacher.put(
        path(problem, f"/variants/{added['id']}"),
        json=variant_body(title=None, statement="Print a + b + c."),
    )

    assert response.status_code == 200, response.text
    edited = response.json()["variants"][1]
    assert (edited["title"], edited["statement"]) == (None, "Print a + b + c.")
    assert edited["check"]["status"] == "checking"
    assert edited["check"]["submission_id"] != added["check"]["submission_id"]


def test_the_original_changes_only_through_the_problem(as_teacher, problem):
    original = path(problem, f"/variants/{problem['variants'][0]['id']}")

    assert as_teacher.put(original, json=variant_body()).status_code == 409
    assert as_teacher.patch(original, json={"approved": False}).status_code == 409
    assert as_teacher.delete(original).status_code == 409
    assert as_teacher.delete(path(problem, "/variants/999")).status_code == 404


def test_deleting_a_variant(as_teacher, sqlite_db, problem):
    added = add_variant(as_teacher, problem)

    assert as_teacher.delete(path(problem, f"/variants/{added['id']}")).status_code == 204
    assert len(as_teacher.get(path(problem)).json()["variants"]) == 1
    assert sqlite_db.get(Variant, added["id"]) is None


def seat_everyone(api, problem_id: int, students) -> dict:
    exam = api.post(
        "/api/exams",
        json={
            "title": "Exam",
            "questions": [{"problem_id": problem_id}],
            "duration_minutes": 60,
            "languages": ["python"],
            "rows": 2,
            "cols": 2,
        },
    ).json()
    plan = {"students": [{"roll_no": student.roll_no} for student in students]}
    assert api.put(f"/api/exams/{exam['id']}/seats", json=plan).status_code == 200
    return exam


def exam_sessions(api, exam: dict) -> list[dict]:
    return api.get(f"/api/exams/{exam['id']}").json()["sessions"]


def test_seated_variants_are_kept(as_teacher, sqlite_db, pool_problem, students):
    exam = seat_everyone(as_teacher, pool_problem.id, students)
    problem = {"id": pool_problem.id}
    number = max(
        session["answers"][0]["variant_number"] for session in exam_sessions(as_teacher, exam)
    )
    seated = pool_problem.variants[number]

    response = as_teacher.delete(path(problem, f"/variants/{seated.id}"))
    assert response.status_code == 409
    assert response.json()["detail"].startswith("Students are seated with this variant")

    as_teacher.post(f"/api/exams/{exam['id']}/start")
    response = as_teacher.put(path(problem, f"/variants/{seated.id}"), json=variant_body())
    assert response.status_code == 409
    assert "an exam that has started" in response.json()["detail"]


def test_an_exam_wont_start_with_a_variant_no_longer_approved(
    as_teacher, sqlite_db, pool_problem, students
):
    exam = seat_everyone(as_teacher, pool_problem.id, students)
    # Any seated variant but the original, which is always approved
    number = max(
        session["answers"][0]["variant_number"] for session in exam_sessions(as_teacher, exam)
    )
    seated = pool_problem.variants[number]
    as_teacher.patch(
        path({"id": pool_problem.id}, f"/variants/{seated.id}"), json={"approved": False}
    )

    response = as_teacher.post(f"/api/exams/{exam['id']}/start")

    assert response.status_code == 409
    assert response.json()["detail"] == (
        f"Q1 V{number} is no longer approved. Approve it again, or seat the students again."
    )
