import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app import models  # noqa: F401  (registers every table on Base.metadata)
from app.auth import SESSION_COOKIE
from app.db import Base, get_db
from app.main import app
from app.models import Problem, Role, TestCase, User, Variant
from app.security import create_token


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
