import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app import (
    models,  # noqa: F401  (registers every table on Base.metadata)
    viva,
)
from app.api.auth import _wrong as wrong_passwords
from app.api.health import get_sandbox
from app.auth import SESSION_COOKIE
from app.db import Base, get_db
from app.grading import grade, submit
from app.main import app
from app.models import Exam, Problem, Role, SubmissionKind, TestCase, User, Variant
from app.security import create_token
from tests.fakes import FakeLLM, FakeSandbox, viva_questions


@pytest.fixture
def engine():
    """A fresh in-memory database with every table, shared by all sessions in one test."""
    engine = create_engine(
        "sqlite://", poolclass=StaticPool, connect_args={"check_same_thread": False}
    )

    @event.listens_for(engine, "connect")
    def enforce_foreign_keys(connection, _):
        # SQLite ignores foreign keys (and so ON DELETE CASCADE) unless asked, unlike Postgres
        connection.execute("PRAGMA foreign_keys = ON")

    Base.metadata.create_all(engine)
    yield engine
    engine.dispose()


@pytest.fixture
def sqlite_db(engine):
    with Session(engine, expire_on_commit=False) as session:
        yield session


@pytest.fixture
def client():
    yield TestClient(app)
    app.dependency_overrides.clear()
    wrong_passwords.clear()


@pytest.fixture
def teacher(sqlite_db):
    user = User(
        name="A. Sharma", email="a.sharma@college.edu", role=Role.teacher, password_hash="!"
    )
    sqlite_db.add(user)
    sqlite_db.commit()
    return user


@pytest.fixture
def variant(sqlite_db, teacher):
    """A + B: one sample test and two hidden ones."""
    variant = Variant(
        number=0,
        statement="Print the sum of two integers.",
        solution="a, b = map(int, input().split())\nprint(a + b)\n",
        solution_language="python",
        tests=[
            TestCase(position=0, input="2 3\n", expected_output="5\n", sample=True),
            TestCase(position=1, input="10 20\n", expected_output="30\n"),
            TestCase(position=2, input="-4 4\n", expected_output="0\n"),
        ],
    )
    sqlite_db.add(Problem(title="A + B", created_by=teacher.id, variants=[variant]))
    sqlite_db.commit()
    return variant


@pytest.fixture
def as_teacher(client, sqlite_db, teacher):
    """The test client on the test database, signed in as the teacher."""
    app.dependency_overrides[get_db] = lambda: sqlite_db
    client.cookies.set(SESSION_COOKIE, create_token(teacher.id))
    return client


@pytest.fixture
def students(sqlite_db):
    """Four students, roll numbers 2323501 to 2323504."""
    users = [
        User(
            name=f"Student {n}",
            email=f"s{n}@college.edu",
            roll_no=f"232350{n}",
            role=Role.student,
            password_hash="!",
        )
        for n in range(1, 5)
    ]
    sqlite_db.add_all(users)
    sqlite_db.commit()
    return users


@pytest.fixture
def pool_problem(sqlite_db, teacher):
    """A + B with five variants (V0 to V4), each with one sample and two hidden tests, and
    each solution already checked, so all five can go to students."""
    variants = [
        Variant(
            number=number,
            statement=f"V{number}: print the sum of two integers.",
            solution="a, b = map(int, input().split())\nprint(a + b)\n",
            solution_language="python",
            tests=[
                TestCase(
                    position=0,
                    input=f"{number} 1\n",
                    expected_output=f"{number + 1}\n",
                    sample=True,
                ),
                TestCase(position=1, input=f"{number} 20\n", expected_output=f"{number + 20}\n"),
                TestCase(position=2, input=f"-{number} {number}\n", expected_output="0\n"),
            ],
        )
        for number in range(5)
    ]
    problem = Problem(title="A + B", created_by=teacher.id, variants=variants)
    sqlite_db.add(problem)
    sqlite_db.flush()
    for variant in variants:
        check = submit(
            sqlite_db, variant, teacher, SubmissionKind.solution_check, "python", variant.solution
        )
        sqlite_db.commit()
        grade(sqlite_db, check.id, FakeSandbox())
    return problem


@pytest.fixture
def draft(as_teacher, pool_problem, students) -> dict:
    exam = as_teacher.post(
        "/api/exams",
        json={
            "title": "DS Lab: Practical Exam 1",
            "questions": [{"problem_id": pool_problem.id}],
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


VIVA_CODE = "a, b = map(int, input().split())\nprint(a + b)\n"


@pytest.fixture
def exam_path(live) -> str:
    return f"/api/student/exams/{live['id']}"


@pytest.fixture
def handed_in(sqlite_db, live, simran, exam_path, students):
    """The first student has handed in A + B, graded with full marks. Returns the session."""
    app.dependency_overrides[get_sandbox] = lambda: FakeSandbox()
    simran.post(f"{exam_path}/start")
    simran.post(f"{exam_path}/submit", json={"language": "python", "code": VIVA_CODE})
    sqlite_db.expire_all()
    [session] = [
        s for s in sqlite_db.get(Exam, live["id"]).sessions if s.student_id == students[0].id
    ]
    grade(sqlite_db, session.answers[0].submission_id, FakeSandbox())
    return session


@pytest.fixture
def answering(sqlite_db, handed_in):
    viva.write_questions(sqlite_db, handed_in.id, FakeSandbox(), FakeLLM(viva_questions()))
    return handed_in


@pytest.fixture
def scored(sqlite_db, simran, exam_path, answering):
    ids = [q.id for q in answering.viva]
    for qid, text in zip(ids, ["To read both numbers", "Read a third value", "15"], strict=True):
        simran.put(f"{exam_path}/viva/{qid}", json={"answer": text})
    simran.post(f"{exam_path}/viva/finish")
    viva.score(
        sqlite_db,
        answering.id,
        FakeLLM({"score": 2, "reason": "Exact."}, {"score": 1, "reason": "Vague."}),
    )
    return answering
