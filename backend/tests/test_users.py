import pytest
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app import users
from app.auth import find_user
from app.models import Role, User
from app.security import verify_password


@pytest.fixture
def cli(engine, monkeypatch):
    """Runs `python -m app.users ...` against the test database, typing `password` at prompts."""
    monkeypatch.setattr(users, "SessionLocal", lambda: Session(engine, expire_on_commit=False))

    def run(*argv: str, password: str = "a-good-password") -> int:
        monkeypatch.setattr(users.getpass, "getpass", lambda prompt: password)
        return users.main(list(argv))

    return run


def count(db: Session) -> int:
    return db.scalar(select(func.count()).select_from(User))


def test_add_teacher_and_student(cli, sqlite_db):
    assert cli("add-teacher", "--name", "A. Sharma", "--email", "A.Sharma@College.edu") == 0
    assert (
        cli("add-student", "--name", "Simran Kaur", "--roll-no", "2323512", "--email", "s@c.edu")
        == 0
    )

    teacher = find_user(sqlite_db, "a.sharma@college.edu")
    student = find_user(sqlite_db, "2323512")
    assert (teacher.role, teacher.roll_no) == (Role.teacher, None)
    assert student.role == Role.student
    assert verify_password("a-good-password", student.password_hash)


def test_two_teachers_without_roll_numbers_dont_clash(cli, sqlite_db):
    cli("add-teacher", "--name", "A. Sharma", "--email", "a@college.edu")

    assert cli("add-teacher", "--name", "B. Verma", "--email", "b@college.edu") == 0
    assert count(sqlite_db) == 2


@pytest.mark.parametrize(
    "argv",
    [
        ("add-student", "--name", "Copy", "--roll-no", "2323512", "--email", "new@c.edu"),
        ("add-teacher", "--name", "Copy", "--email", "S@C.EDU"),
    ],
)
def test_taken_roll_number_or_email_is_refused(cli, sqlite_db, capsys, argv):
    cli("add-student", "--name", "Simran Kaur", "--roll-no", "2323512", "--email", "s@c.edu")

    assert cli(*argv) == 1
    assert "Simran Kaur already has that email or roll number" in capsys.readouterr().err
    assert count(sqlite_db) == 1


def test_short_password_is_asked_again(cli, monkeypatch):
    answers = iter(["short", "long-enough-now", "long-enough-now"])
    monkeypatch.setattr(users.getpass, "getpass", lambda prompt: next(answers))

    assert users.ask_password() == "long-enough-now"


def test_demo_accounts_can_sign_in_and_running_it_twice_is_fine(cli, sqlite_db):
    assert cli("demo") == 0
    assert cli("demo") == 0

    assert count(sqlite_db) == 2
    student = find_user(sqlite_db, "9990001")
    assert verify_password(users.DEMO_PASSWORD, student.password_hash)


def test_set_password_and_remove(cli, sqlite_db):
    cli("demo")

    assert cli("set-password", "9990001", password="a-new-password") == 0
    sqlite_db.expire_all()
    assert verify_password("a-new-password", find_user(sqlite_db, "9990001").password_hash)

    assert cli("remove", "teacher@example.com") == 0
    assert find_user(sqlite_db, "teacher@example.com") is None
    assert cli("remove", "teacher@example.com") == 1
