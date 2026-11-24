from datetime import UTC, datetime, timedelta

import jwt
import pytest
from argon2 import PasswordHasher
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.auth import SESSION_COOKIE, Student, Teacher
from app.config import get_settings
from app.db import get_db
from app.main import app
from app.models import Role, User
from app.security import ALGORITHM, create_token, hash_password, verify_password

PASSWORD = "correct horse battery"


def add(db, name: str, role: Role, email: str, roll_no: str | None = None, password_hash=None):
    user = User(
        name=name,
        email=email,
        role=role,
        roll_no=roll_no,
        password_hash=password_hash or hash_password(PASSWORD),
    )
    db.add(user)
    db.commit()
    return user


@pytest.fixture
def people(sqlite_db):
    app.dependency_overrides[get_db] = lambda: sqlite_db
    return {
        "teacher": add(sqlite_db, "A. Sharma", Role.teacher, "a.sharma@college.edu"),
        "student": add(sqlite_db, "Simran Kaur", Role.student, "simran@college.edu", "2323512"),
    }


def login(client, login_id: str, password: str = PASSWORD):
    return client.post("/api/auth/login", json={"login": login_id, "password": password})


def test_student_signs_in_with_roll_number(client, people):
    response = login(client, "2323512")

    assert response.status_code == 200
    assert response.json() == {
        "id": people["student"].id,
        "name": "Simran Kaur",
        "role": "student",
        "email": "simran@college.edu",
        "roll_no": "2323512",
    }
    cookie = response.headers["set-cookie"]
    assert cookie.startswith(f"{SESSION_COOKIE}=")
    assert "HttpOnly" in cookie
    assert "Path=/api" in cookie
    assert "SameSite=lax" in cookie
    assert "Secure" not in cookie  # plain http, as on the developer's laptop


def test_the_cookie_is_secure_over_https(client, people):
    """On the lab's Wi-Fi nginx serves https and says so; the cookie then never goes in clear."""
    response = client.post(
        "/api/auth/login",
        json={"login": "2323512", "password": PASSWORD},
        headers={"X-Forwarded-Proto": "https"},
    )

    assert "Secure" in response.headers["set-cookie"]


def test_teacher_signs_in_with_email_in_any_case(client, people):
    response = login(client, "  A.Sharma@College.EDU ")

    assert response.status_code == 200
    assert response.json()["role"] == "teacher"


@pytest.mark.parametrize(
    ("login_id", "password"),
    [("2323512", "wrong password"), ("2323599", PASSWORD), ("nobody@college.edu", PASSWORD)],
)
def test_wrong_details_get_one_answer_that_reveals_nothing(client, people, login_id, password):
    response = login(client, login_id, password)

    assert response.status_code == 401
    assert response.json() == {"detail": "Wrong roll number, email or password."}
    assert "set-cookie" not in response.headers


def test_five_wrong_passwords_make_that_laptop_wait(client, people):
    for _ in range(5):
        assert login(client, "2323512", "a guess").status_code == 401

    response = login(client, "2323512")

    assert response.status_code == 429
    assert response.json() == {"detail": "Too many wrong passwords. Wait a minute and try again."}
    assert "set-cookie" not in response.headers


def test_wrong_passwords_never_lock_out_another_laptop_or_login(client, people):
    for _ in range(5):
        login(client, "2323512", "a guess")

    # The same student on their own laptop (behind nginx), and someone else on the guesser's
    own_laptop = client.post(
        "/api/auth/login",
        json={"login": "2323512", "password": PASSWORD},
        headers={"x-forwarded-for": "192.168.1.20"},
    )
    assert own_laptop.status_code == 200
    assert login(client, "a.sharma@college.edu").status_code == 200


def test_the_wait_ends_after_a_minute_and_a_right_password_clears_the_count(
    client, people, monkeypatch
):
    clock = [1000.0]
    monkeypatch.setattr("app.api.auth.time.monotonic", lambda: clock[0])
    for _ in range(4):
        login(client, "2323512", "a guess")
    assert login(client, "2323512").status_code == 200
    for _ in range(5):
        login(client, "2323512", "a guess")
    assert login(client, "2323512").status_code == 429

    clock[0] += 61

    assert login(client, "2323512").status_code == 200


def test_me_returns_the_signed_in_user(client, people):
    login(client, "a.sharma@college.edu")

    response = client.get("/api/auth/me")

    assert response.status_code == 200
    assert response.json()["name"] == "A. Sharma"


def test_me_without_a_session_is_401(client, people):
    response = client.get("/api/auth/me")

    assert response.status_code == 401
    assert response.json() == {"detail": "Please sign in."}


def test_sign_out_ends_the_session_and_invalidates_copied_token(client, people):
    login(client, "2323512")
    copied_cookie = client.cookies.get(SESSION_COOKIE)
    assert copied_cookie is not None

    logout = client.post("/api/auth/logout", headers={"X-Forwarded-Proto": "https"})
    assert logout.status_code == 204
    assert "Secure" in logout.headers["set-cookie"]
    assert client.get("/api/auth/me").status_code == 401

    # Replaying a copied cookie from a shared lab PC is refused
    client.cookies.set(SESSION_COOKIE, copied_cookie)
    assert client.get("/api/auth/me").status_code == 401
    # Signing out without a cookie still succeeds
    assert client.post("/api/auth/logout").status_code == 204


def forged(user_id: int, secret: str, expires_in: timedelta = timedelta(hours=1)) -> str:
    now = datetime.now(UTC)
    payload = {"sub": str(user_id), "iat": now, "exp": now + expires_in}
    return jwt.encode(payload, secret, algorithm=ALGORITHM)


@pytest.mark.parametrize(
    "make_token",
    [
        pytest.param(lambda uid: forged(uid, "a-guessed-secret-of-32-characters"), id="forged"),
        pytest.param(
            lambda uid: forged(uid, get_settings().jwt_secret, timedelta(seconds=-1)),
            id="expired",
        ),
        pytest.param(lambda uid: create_token(uid) + "x", id="tampered"),
        pytest.param(lambda uid: "not-a-token", id="garbage"),
        pytest.param(lambda uid: create_token(uid + 1000), id="unknown user"),
    ],
)
def test_bad_session_cookies_are_refused(client, people, make_token):
    client.cookies.set(SESSION_COOKIE, make_token(people["teacher"].id))

    assert client.get("/api/auth/me").status_code == 401


def test_removed_account_is_signed_out_at_once(client, people, sqlite_db):
    login(client, "2323512")
    sqlite_db.delete(people["student"])
    sqlite_db.commit()

    assert client.get("/api/auth/me").status_code == 401


def test_passwords_are_stored_as_argon2id(people):
    stored = people["student"].password_hash

    assert stored.startswith("$argon2id$")
    assert PASSWORD not in stored
    assert verify_password(PASSWORD, stored)


def test_old_password_hash_is_upgraded_at_sign_in(client, sqlite_db):
    app.dependency_overrides[get_db] = lambda: sqlite_db
    weak = PasswordHasher(time_cost=1, memory_cost=8192).hash(PASSWORD)
    user = add(sqlite_db, "Old Account", Role.student, "old@college.edu", "2323001", weak)

    assert login(client, "2323001").status_code == 200

    sqlite_db.refresh(user)
    assert user.password_hash != weak
    assert verify_password(PASSWORD, user.password_hash)


@pytest.fixture
def guarded(sqlite_db):
    """A tiny app with one route per role, to test the guards on their own."""
    guarded = FastAPI()

    @guarded.get("/teacher-only")
    def teacher_only(user: Teacher) -> str:
        return user.name

    @guarded.get("/student-only")
    def student_only(user: Student) -> str:
        return user.name

    guarded.dependency_overrides[get_db] = lambda: sqlite_db
    return TestClient(guarded)


@pytest.mark.parametrize(
    ("who", "path", "status"),
    [
        ("teacher", "/teacher-only", 200),
        ("student", "/student-only", 200),
        ("student", "/teacher-only", 403),
        ("teacher", "/student-only", 403),
        (None, "/teacher-only", 401),
        (None, "/student-only", 401),
    ],
)
def test_each_role_reaches_only_its_own_routes(guarded, people, who, path, status):
    if who:
        guarded.cookies.set(SESSION_COOKIE, create_token(people[who].id))

    assert guarded.get(path).status_code == status
