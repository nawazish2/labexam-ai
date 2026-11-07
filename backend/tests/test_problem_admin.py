import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.db import Base, get_db
from app.main import app
from app.models import Submission
from app.seed import seed

NEW = {"title": "Double it", "statement": "Print twice the number."}


@pytest.fixture
def db():
    engine = create_engine(
        "sqlite://", poolclass=StaticPool, connect_args={"check_same_thread": False}
    )
    Base.metadata.create_all(engine)
    with Session(engine) as session:
        seed(session)
        yield session


@pytest.fixture
def client(db):
    app.dependency_overrides[get_db] = lambda: db
    yield TestClient(app)
    app.dependency_overrides.clear()


def sign_in(client, email):
    client.post("/api/auth/logout")
    response = client.post("/api/auth/login", json={"email": email, "password": "labexam"})
    assert response.status_code == 200
    return client


@pytest.fixture
def teacher(client):
    return sign_in(client, "teacher@labexam.test")


def create(client, **extra):
    response = client.post("/api/teacher/problems", json={**NEW, **extra})
    assert response.status_code == 201
    return response.json()


def add_test(client, problem_id, stdin="1\n", expected="2\n", **extra):
    return client.post(
        f"/api/teacher/problems/{problem_id}/tests",
        json={"stdin": stdin, "expected_stdout": expected, **extra},
    )


def test_students_and_visitors_cannot_use_teacher_routes(client):
    assert client.get("/api/teacher/problems").status_code == 401

    sign_in(client, "student1@labexam.test")

    assert client.get("/api/teacher/problems").status_code == 403
    assert client.post("/api/teacher/problems", json=NEW).status_code == 403
    assert client.get("/api/teacher/problems/1").status_code == 403
    assert add_test(client, 1).status_code == 403
    assert client.delete("/api/teacher/problems/1").status_code == 403


def test_list_counts_sample_hidden_tests_and_submissions(teacher):
    row = teacher.get("/api/teacher/problems").json()[0]

    assert row["title"] == "Sum of two numbers"
    assert (row["sample_tests"], row["hidden_tests"], row["submissions"]) == (2, 3, 0)


def test_create_gives_default_limits_and_no_tests(teacher):
    problem = create(teacher)

    assert problem["time_limit_ms"] == 2000
    assert problem["memory_limit_mb"] == 256
    assert problem["locked"] is False
    assert problem["tests"] == []


@pytest.mark.parametrize(
    "bad",
    [
        {"title": ""},
        {"statement": ""},
        {"time_limit_ms": 99},
        {"time_limit_ms": 10_001},
        {"memory_limit_mb": 15},
        {"memory_limit_mb": 1025},
    ],
)
def test_values_outside_the_ranges_are_rejected(teacher, bad):
    response = teacher.post("/api/teacher/problems", json={**NEW, **bad})

    assert response.status_code == 422


def test_new_tests_are_hidden_and_numbered_in_order(teacher):
    problem = create(teacher)

    add_test(teacher, problem["id"], "1\n", "2\n")
    result = add_test(teacher, problem["id"], "3\n", "6\n", is_sample=True).json()

    assert [(t["position"], t["is_sample"]) for t in result["tests"]] == [(1, False), (2, True)]


def test_change_and_delete_a_test(teacher):
    problem = create(teacher)
    tests = add_test(teacher, problem["id"]).json()["tests"]
    test_id = tests[0]["id"]

    changed = teacher.patch(
        f"/api/teacher/problems/{problem['id']}/tests/{test_id}",
        json={"expected_stdout": "99\n", "is_sample": True},
    ).json()["tests"][0]
    assert (changed["expected_stdout"], changed["is_sample"], changed["stdin"]) == (
        "99\n",
        True,
        "1\n",
    )

    after = teacher.delete(f"/api/teacher/problems/{problem['id']}/tests/{test_id}").json()
    assert after["tests"] == []


def test_a_test_of_another_problem_is_not_found(teacher):
    first, second = create(teacher), create(teacher, title="Other")
    test_id = add_test(teacher, first["id"]).json()["tests"][0]["id"]

    response = teacher.delete(f"/api/teacher/problems/{second['id']}/tests/{test_id}")

    assert response.status_code == 404


def test_delete_removes_the_problem_and_its_tests(teacher):
    problem = create(teacher)
    add_test(teacher, problem["id"])

    assert teacher.delete(f"/api/teacher/problems/{problem['id']}").status_code == 204
    assert teacher.get(f"/api/teacher/problems/{problem['id']}").status_code == 404


def test_first_submission_locks_tests_limits_and_delete(teacher, db):
    db.add(Submission(user_id=2, problem_id=1, language="python", source="x"))
    db.commit()
    base = "/api/teacher/problems/1"

    assert teacher.get(base).json()["locked"] is True
    assert add_test(teacher, 1).status_code == 409
    assert teacher.patch(f"{base}/tests/1", json={"stdin": "x"}).status_code == 409
    assert teacher.delete(f"{base}/tests/1").status_code == 409
    assert teacher.patch(base, json={"time_limit_ms": 500}).status_code == 409
    assert teacher.delete(base).status_code == 409


def test_a_locked_problem_still_allows_title_and_statement_changes(teacher, db):
    db.add(Submission(user_id=2, problem_id=1, language="python", source="x"))
    db.commit()

    result = teacher.patch(
        "/api/teacher/problems/1", json={"title": "Sum", "statement": "Fixed a typo."}
    ).json()

    assert (result["title"], result["statement"]) == ("Sum", "Fixed a typo.")


def test_students_never_see_hidden_tests_of_a_new_problem(teacher, client):
    problem = create(teacher)
    add_test(teacher, problem["id"], "1\n", "2\n", is_sample=True)
    add_test(teacher, problem["id"], "secret\n", "answer\n")

    sign_in(client, "student1@labexam.test")
    seen = client.get(f"/api/problems/{problem['id']}").json()

    assert seen["samples"] == [{"stdin": "1\n", "expected_stdout": "2\n"}]
    assert "secret" not in str(seen)
