"""Add and manage accounts from the command line, until the Students page can do it. Run inside
the api container, for example `docker compose exec api python -m app.users demo`:

    demo                                                  demo teacher and student to try the app
    add-teacher --name "A. Sharma" --email a.sharma@college.edu
    add-student --name "Simran Kaur" --roll-no 2323512 --email simran@college.edu
    set-password 2323512                                  roll number or email
    remove teacher@example.com                            roll number or email

New passwords are typed at a hidden prompt, so they never land in the shell history.
"""

import argparse
import getpass
import sys

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.auth import find_user
from app.db import SessionLocal
from app.models import Role, User
from app.security import hash_password

MIN_PASSWORD_LENGTH = 8
DEMO_PASSWORD = "labexam-demo"
# 9990001 can't clash with a real roll number, and example.com is reserved for examples
DEMO_ACCOUNTS = [
    ("Demo Teacher", "teacher@example.com", Role.teacher, None),
    ("Demo Student", "student@example.com", Role.student, "9990001"),
]


class AccountError(Exception):
    pass


def add_user(
    db: Session, name: str, email: str, role: Role, roll_no: str | None, password: str
) -> User:
    email = email.strip().lower()
    roll_no = roll_no.strip() if roll_no else None
    if "@" not in email:
        raise AccountError(f"{email!r} is not an email address.")
    if roll_no and "@" in roll_no:
        raise AccountError("A roll number can't contain @.")
    clash = User.email == email
    if roll_no:
        clash = or_(clash, User.roll_no == roll_no)
    taken = db.scalar(select(User).where(clash))
    if taken:
        raise AccountError(f"{taken.name} already has that email or roll number.")

    user = User(
        name=name.strip(),
        email=email,
        role=role,
        roll_no=roll_no,
        password_hash=hash_password(password),
    )
    db.add(user)
    db.commit()
    return user


def ask_password() -> str:
    while True:
        password = getpass.getpass("New password: ")
        if len(password) < MIN_PASSWORD_LENGTH:
            print(f"Use at least {MIN_PASSWORD_LENGTH} characters.")
        elif getpass.getpass("Type it again: ") != password:
            print("The two didn't match. Try again.")
        else:
            return password


def demo(db: Session) -> None:
    for name, email, role, roll_no in DEMO_ACCOUNTS:
        if find_user(db, email) is None:
            add_user(db, name, email, role, roll_no, DEMO_PASSWORD)
    print(f"Demo accounts (password {DEMO_PASSWORD}):")
    print("  Teacher  sign in with teacher@example.com")
    print("  Student  sign in with 9990001")
    print("Anyone who knows these can sign in, so remove them before the team trial:")
    print("  python -m app.users remove teacher@example.com")
    print("  python -m app.users remove 9990001")


def existing_user(db: Session, login: str) -> User:
    user = find_user(db, login)
    if user is None:
        raise AccountError(f"Nobody signs in with {login!r}.")
    return user


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m app.users", description=__doc__.split("\n")[0])
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("demo", help="create a demo teacher and student")
    teacher = commands.add_parser("add-teacher", help="add a teacher (signs in with email)")
    teacher.add_argument("--name", required=True)
    teacher.add_argument("--email", required=True)
    student = commands.add_parser("add-student", help="add a student (signs in with roll number)")
    student.add_argument("--name", required=True)
    student.add_argument("--roll-no", required=True)
    student.add_argument("--email", required=True)
    for command in ("set-password", "remove"):
        commands.add_parser(command).add_argument("login", help="roll number or email")
    args = parser.parse_args(argv)

    with SessionLocal() as db:
        try:
            if args.command == "demo":
                demo(db)
            elif args.command == "add-teacher":
                user = add_user(db, args.name, args.email, Role.teacher, None, ask_password())
                print(f"Added teacher {user.name}; they sign in with {user.email}.")
            elif args.command == "add-student":
                user = add_user(
                    db, args.name, args.email, Role.student, args.roll_no, ask_password()
                )
                print(f"Added student {user.name}; they sign in with {user.roll_no}.")
            elif args.command == "set-password":
                user = existing_user(db, args.login)
                user.password_hash = hash_password(ask_password())
                db.commit()
                print(f"Changed the password for {user.name}.")
            elif args.command == "remove":
                user = existing_user(db, args.login)
                db.delete(user)
                db.commit()
                print(f"Removed {user.name}.")
        except AccountError as error:
            print(error, file=sys.stderr)
            return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
