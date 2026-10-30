import pytest
from sqlalchemy import func, select

from app.api.health import get_sandbox
from app.auth import SESSION_COOKIE
from app.grading import grade, submit
from app.main import app
from app.models import Job, Role, SubmissionKind, TestCase, User
from app.sandbox import SandboxError
from app.security import create_token
from tests.fakes import FakeSandbox, ran

SOLUTION = "a, b = map(int, input().split())\nprint(a + b)\n"


def problem_body(**changes) -> dict:
    return {
        "title": "  A + B  ",
        "statement": "Read two integers and print their sum.",
        "solution": SOLUTION,
        "solution_language": "python",
        "tests": [
            {"input": "2 3\n", "expected_output": "5\n", "sample": True},
            {"input": "10 20\n", "expected_output": "30\n"},
            {"input": "-4 4\n", "expected_output": "0\n"},
        ],
        **changes,
    }


def create(api, **changes) -> dict:
    response = api.post("/api/problems", json=problem_body(**changes))
    assert response.status_code == 201, response.text
    return response.json()


def run_check(db, problem: dict, sandbox: FakeSandbox | None = None) -> None:
    """Does the worker's part: grades the original's solution check."""
    grade(db, problem["variants"][0]["check"]["submission_id"], sandbox or FakeSandbox())


def test_creating_a_problem_saves_the_original_and_checks_its_solution(as_teacher, sqlite_db):
    problem = create(as_teacher)

    assert problem["title"] == "A + B"
    assert (problem["time_limit_ms"], problem["memory_limit_mb"]) == (2000, 256)
    [original] = problem["variants"]
    assert original["number"] == 0
    assert original["solution"] == SOLUTION
    assert [(test["input"], test["sample"]) for test in original["tests"]] == [
        ("2 3\n", True),
        ("10 20\n", False),
        ("-4 4\n", False),
    ]
    assert original["check"]["status"] == "checking"
    assert sqlite_db.scalar(select(func.count()).select_from(Job)) == 1


def test_the_check_passes_when_the_solution_passes_every_test(as_teacher, sqlite_db):
    problem = create(as_teacher)
    run_check(sqlite_db, problem)

    check = as_teacher.get(f"/api/problems/{problem['id']}").json()["variants"][0]["check"]

    assert check["status"] == "passed"


def test_the_check_fails_when_an_expected_output_is_wrong(as_teacher, sqlite_db):
    tests = problem_body()["tests"]
    tests[2]["expected_output"] = "1\n"  # a typo by the teacher
    problem = create(as_teacher, tests=tests)
    run_check(sqlite_db, problem)

    [summary] = as_teacher.get("/api/problems").json()

    assert summary["check"]["status"] == "failed"


def test_a_sample_the_solution_gets_wrong_also_fails_the_check(as_teacher, sqlite_db):
    problem = create(as_teacher)
    run_check(sqlite_db, problem, FakeSandbox(lambda stdin: ran("30\n")))

    [summary] = as_teacher.get("/api/problems").json()

    assert summary["check"]["status"] == "failed"


def test_listing_problems(as_teacher):
    create(as_teacher, title="First")
    second = create(as_teacher, title="Second")

    problems = as_teacher.get("/api/problems").json()

    assert [problem["title"] for problem in problems] == ["Second", "First"]
    assert problems[0]["id"] == second["id"]
    assert problems[0]["variants"] == 0
    assert problems[0]["check"]["status"] == "checking"
    assert (problems[0]["hidden_tests"], problems[0]["exams"], problems[0]["language"]) == (
        2,
        0,
        "python",
    )


@pytest.mark.parametrize(
    ("changes", "message"),
    [
        (
            {"tests": [{"input": "1 1\n", "expected_output": "2\n", "sample": True}]},
            "Add at least one hidden test",
        ),
        ({"tests": []}, "at least 1 item"),
        ({"title": "   "}, "at least 1 character"),
        ({"solution_language": "rust"}, "'c', 'cpp', 'java', 'python' or 'sql'"),
        ({"time_limit_ms": 60_000}, "less than or equal to 10000"),
    ],
)
def test_problems_that_cant_work_are_refused(as_teacher, changes, message):
    response = as_teacher.post("/api/problems", json=problem_body(**changes))

    assert response.status_code == 422
    assert message in response.text


def test_only_teachers_can_use_problems(client, sqlite_db, as_teacher):
    student = User(
        name="Simran Kaur", email="s@c.edu", roll_no="2323512", role=Role.student, password_hash="!"
    )
    sqlite_db.add(student)
    sqlite_db.commit()

    client.cookies.set(SESSION_COOKIE, create_token(student.id))
    assert client.get("/api/problems").status_code == 403
    assert client.post("/api/problems", json=problem_body()).status_code == 403

    client.cookies.clear()
    assert client.get("/api/problems").status_code == 401


def test_editing_replaces_the_tests_and_checks_again(as_teacher, sqlite_db):
    problem = create(as_teacher)
    first_check = problem["variants"][0]["check"]["submission_id"]
    run_check(sqlite_db, problem)
    body = problem_body(
        title="A + B (big numbers)",
        time_limit_ms=1000,
        tests=[{"input": "1000000000 1000000000\n", "expected_output": "2000000000\n"}],
    )

    response = as_teacher.put(f"/api/problems/{problem['id']}", json=body)

    assert response.status_code == 200
    edited = response.json()
    assert (edited["title"], edited["time_limit_ms"]) == ("A + B (big numbers)", 1000)
    [original] = edited["variants"]
    assert [test["input"] for test in original["tests"]] == ["1000000000 1000000000\n"]
    assert original["check"]["status"] == "checking"
    assert original["check"]["submission_id"] != first_check
    assert edited["updated_at"] >= problem["updated_at"]
    assert sqlite_db.scalar(select(func.count()).select_from(TestCase)) == 1


def test_deleting_a_problem(as_teacher, sqlite_db):
    problem = create(as_teacher)

    assert as_teacher.delete(f"/api/problems/{problem['id']}").status_code == 204
    assert as_teacher.get(f"/api/problems/{problem['id']}").status_code == 404
    assert sqlite_db.scalar(select(func.count()).select_from(TestCase)) == 0


def test_a_problem_students_have_answered_is_locked(as_teacher, sqlite_db, teacher, variant):
    submit(sqlite_db, variant, teacher, SubmissionKind.answer, "python", SOLUTION)
    sqlite_db.commit()
    path = f"/api/problems/{variant.problem_id}"

    edit = as_teacher.put(path, json=problem_body())
    delete = as_teacher.delete(path)

    assert edit.status_code == delete.status_code == 409
    assert edit.json()["detail"].startswith("Students have answered this problem")


@pytest.mark.parametrize("method", ["get", "put", "delete"])
def test_a_missing_problem_is_404(as_teacher, method):
    kwargs = {"json": problem_body()} if method == "put" else {}

    response = as_teacher.request(method, "/api/problems/999", **kwargs)

    assert response.status_code == 404
    assert response.json() == {"detail": "There is no such problem."}


def test_the_teachers_own_viva_questions_are_kept(as_teacher):
    fallbacks = [{"question": "Why int()?", "answer": "input() gives text."}]

    problem = create(as_teacher, viva_fallbacks=fallbacks)
    cleared = as_teacher.put(f"/api/problems/{problem['id']}", json=problem_body()).json()

    assert problem["viva_fallbacks"] == fallbacks
    assert cleared["viva_fallbacks"] == []


def test_a_solution_runs_on_inputs_to_fill_expected_outputs(as_teacher):
    sandbox = FakeSandbox()
    app.dependency_overrides[get_sandbox] = lambda: sandbox
    body = {
        "solution": "print(sum(...))",
        "solution_language": "python",
        "inputs": ["2 3\n", "1 1\n"],
    }

    done = as_teacher.post("/api/problems/outputs", json=body).json()

    assert done == {
        "compile_error": None,
        "outputs": [
            {"status": "Accepted", "output": "5\n", "stderr": ""},
            {"status": "Accepted", "output": "2\n", "stderr": ""},
        ],
    }
    assert sandbox.calls[0]["inputs"] == ["2 3\n", "1 1\n"]
    sandbox.error = SandboxError("down")
    assert as_teacher.post("/api/problems/outputs", json=body).status_code == 503


@pytest.mark.parametrize("limits", [{"time_limit_ms": 100}, {"memory_limit_mb": 64}])
def test_changing_limits_rechecks_every_variant(as_teacher, sqlite_db, pool_problem, limits):
    old_ids = set(sqlite_db.scalars(select(Job.id)).all())
    response = as_teacher.put(f"/api/problems/{pool_problem.id}", json=problem_body(**limits))
    assert response.status_code == 200, response.text
    checks = [v["check"] for v in response.json()["variants"]]
    assert all(check["status"] == "checking" for check in checks)
    queued = sqlite_db.scalars(select(Job).where(Job.id.not_in(old_ids))).all()
    assert len(queued) == len(pool_problem.variants)
