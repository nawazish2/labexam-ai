"""Create the demo accounts and one sample problem: `python -m app.seed`. Safe to run twice."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import SessionLocal
from app.models import Problem, Role, TestCase, User
from app.security import hash_password

PASSWORD = "labexam"

USERS = [
    ("Teacher", "teacher@labexam.test", Role.teacher),
    ("Student One", "student1@labexam.test", Role.student),
    ("Student Two", "student2@labexam.test", Role.student),
]

# (stdin, expected_stdout, is_sample)
SUM_TESTS = [
    ("2 3\n", "5\n", True),
    ("10 20\n", "30\n", True),
    ("-4 4\n", "0\n", False),
    ("1000000 2000000\n", "3000000\n", False),
    ("0 0\n", "0\n", False),
]


def seed(db: Session) -> None:
    for name, email, role in USERS:
        if db.scalar(select(User).where(User.email == email)) is None:
            db.add(User(name=name, email=email, role=role, password_hash=hash_password(PASSWORD)))
    if db.scalar(select(Problem).where(Problem.title == "Sum of two numbers")) is None:
        problem = Problem(
            title="Sum of two numbers",
            statement="Read two integers a and b from one line. Print a + b.",
        )
        db.add(problem)
        db.flush()
        for position, (stdin, expected, is_sample) in enumerate(SUM_TESTS, start=1):
            db.add(
                TestCase(
                    problem_id=problem.id,
                    position=position,
                    stdin=stdin,
                    expected_stdout=expected,
                    is_sample=is_sample,
                )
            )
    db.commit()


if __name__ == "__main__":
    with SessionLocal() as session:
        seed(session)
    print(f"Seeded. Sign in with any of {[u[1] for u in USERS]} and password '{PASSWORD}'.")
