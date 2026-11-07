import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.db import Base, get_db
from app.main import app
from app.seed import seed


@pytest.fixture
def client():
    engine = create_engine(
        "sqlite://", poolclass=StaticPool, connect_args={"check_same_thread": False}
    )
    Base.metadata.create_all(engine)
    with Session(engine) as db:
        seed(db)
        app.dependency_overrides[get_db] = lambda: db
        yield TestClient(app)
    app.dependency_overrides.clear()


def login(client, email="student1@labexam.test", password="labexam"):
    return client.post("/api/auth/login", json={"email": email, "password": password})


def test_login_sets_httponly_cookie_and_returns_role(client):
    response = login(client, "teacher@labexam.test")

    assert response.status_code == 200
    assert response.json()["role"] == "teacher"
    assert "httponly" in response.headers["set-cookie"].lower()


def test_wrong_password_and_unknown_email_give_the_same_error(client):
    wrong_password = login(client, password="nope")
    unknown_email = login(client, email="nobody@labexam.test")

    assert wrong_password.status_code == unknown_email.status_code == 401
    assert wrong_password.json() == unknown_email.json()
    assert "session" not in wrong_password.cookies


def test_me_needs_a_signed_in_user(client):
    assert client.get("/api/auth/me").status_code == 401

    login(client)

    assert client.get("/api/auth/me").json()["email"] == "student1@labexam.test"


def test_logout_removes_the_session(client):
    login(client)
    client.post("/api/auth/logout")

    assert client.get("/api/auth/me").status_code == 401


def test_tampered_cookie_is_rejected(client):
    client.cookies.set("session", "not.a.token")

    assert client.get("/api/auth/me").status_code == 401


def test_health_stays_open_without_login(client):
    assert client.get("/api/problems").status_code == 401
    assert client.get("/api/submissions").status_code == 401
