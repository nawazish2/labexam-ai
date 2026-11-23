"""Sets up a live exam for the load test (loadtest/locustfile.py), and removes it again:

    python -m app.seed load               30 throwaway students seated in a running exam
    python -m app.seed load --students 45
    python -m app.seed remove             everything `load` made, results included

`load` makes a teacher and the students (roll numbers LT001, LT002, ...) who all share one new
password, a five-variant A + B problem whose solutions it checks in the sandbox, and an exam
with every student seated and the clock started. It prints the Locust command to run next.
A student can hand in only once, so run `load` again before each load test; it first removes
what the last one made. Nothing it makes touches real accounts, problems or exams.
"""

import argparse
import sys

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app import exams, grading
from app.api.students import new_password
from app.db import SessionLocal
from app.models import (
    Exam,
    ExamQuestion,
    ExamSession,
    Job,
    JobKind,
    Problem,
    Role,
    SubmissionKind,
    TestCase,
    User,
    Variant,
    utcnow,
)
from app.sandbox import SandboxClient, SandboxError
from app.security import hash_password

TEACHER_EMAIL = "loadtest-teacher@example.com"
ROLL_PREFIX = "LT"
EMAIL_DOMAIN = "loadtest.example.com"
PROBLEM_TITLE = "Load test: A + B"
EXAM_TITLE = "Load test"
SOLUTION = "a, b = map(int, input().split())\nprint(a + b)\n"
# Six seats a row, like a lab bench
COLS = 6


def roll_no(n: int) -> str:
    return f"{ROLL_PREFIX}{n:03d}"


def remove(db: Session) -> int:
    """Removes the load test's exam, problem and accounts. Returns how many accounts went."""
    teachers = select(User.id).where(User.email == TEACHER_EMAIL)
    db.execute(delete(Exam).where(Exam.title == EXAM_TITLE, Exam.created_by.in_(teachers)))
    db.execute(
        delete(Problem).where(Problem.title == PROBLEM_TITLE, Problem.created_by.in_(teachers))
    )
    removed = db.execute(
        delete(User).where((User.email == TEACHER_EMAIL) | User.email.like(f"%@{EMAIL_DOMAIN}"))
    ).rowcount
    db.commit()
    # The database removed the seats and submissions with them; forget the loaded copies
    db.expunge_all()
    return removed


def make_problem(teacher: User) -> Problem:
    """A + B in five variants that differ only in their tests, like the unit tests' pool."""
    variants = [
        Variant(
            number=number,
            title=f"A + B (V{number})" if number else None,
            statement="Read two integers on one line and print their sum.",
            solution=SOLUTION,
            solution_language="python",
            # Kept for the viva: "what does your code print for this input?"
            viva_inputs=[f"{number + 40} 2\n", f"-{number + 3} 10\n"],
            tests=[
                TestCase(
                    position=0,
                    input=f"{number} 1\n",
                    expected_output=f"{number + 1}\n",
                    sample=True,
                ),
                *(
                    TestCase(
                        position=position,
                        input=f"{a} {b}\n",
                        expected_output=f"{a + b}\n",
                    )
                    for position, (a, b) in enumerate(
                        [(number, 20), (-number, number), (10**9, number), (-7, -number)],
                        start=1,
                    )
                ),
            ],
        )
        for number in range(5)
    ]
    return Problem(title=PROBLEM_TITLE, created_by=teacher.id, variants=variants)


def check_solutions(db: Session, problem: Problem, sandbox: SandboxClient) -> None:
    """Runs each variant's solution check here rather than in the worker, so the exam can
    start at once."""
    for variant in problem.variants:
        check = grading.submit(
            db, variant, None, SubmissionKind.solution_check, "python", variant.solution
        )
        # Graded here, so the worker must not grade it too: two runs at once doubled its results
        db.execute(delete(Job).where(Job.kind == JobKind.grade, Job.subject_id == check.id))
        db.commit()
        grading.grade(db, check.id, sandbox)
        if grading.check_state(check) != "passed":
            raise SystemExit(f"V{variant.number}'s solution failed its own tests: {check.status}")


def load(db: Session, students: int, sandbox: SandboxClient) -> tuple[Exam, str]:
    remove(db)
    password = new_password()
    password_hash = hash_password(password)
    teacher = User(
        name="Load Test Teacher",
        email=TEACHER_EMAIL,
        role=Role.teacher,
        password_hash=password_hash,
    )
    users = [
        User(
            name=f"Load Student {n}",
            email=f"{roll_no(n).lower()}@{EMAIL_DOMAIN}",
            roll_no=roll_no(n),
            role=Role.student,
            password_hash=password_hash,
        )
        for n in range(1, students + 1)
    ]
    db.add_all([teacher, *users])
    db.flush()

    problem = make_problem(teacher)
    db.add(problem)
    db.commit()
    check_solutions(db, problem, sandbox)
    pool = exams.variant_pool(db, problem)

    rows = -(-students // COLS)
    exam = Exam(
        title=EXAM_TITLE,
        questions=[
            ExamQuestion(position=0, problem=problem, marks=10, variant_offset=exams.new_offset())
        ],
        duration_minutes=60,
        languages=["python", "cpp", "java"],
        rows=rows,
        cols=COLS,
        created_by=teacher.id,
        # The questions come from Ollama, so this is left out unless --viva asks for it
        viva_marks=0,
    )
    for index, user in enumerate(users):
        row, col = divmod(index, COLS)
        session = ExamSession(student=user, seat_row=row, seat_col=col)
        session.answers = exams.answers_for_seat(session, exam.questions, [pool])
        exam.sessions.append(session)
    db.add(exam)
    exams.start(exam, utcnow())
    db.commit()
    return exam, password


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m app.seed", description=__doc__.split("\n")[0])
    commands = parser.add_subparsers(dest="command", required=True)
    setup = commands.add_parser("load", help="a running exam for the load test")
    setup.add_argument("--students", type=int, default=30, choices=range(1, 301), metavar="N")
    setup.add_argument(
        "--viva", action="store_true", help="give the exam a viva (needs Ollama for questions)"
    )
    commands.add_parser("remove", help="remove everything `load` made")
    args = parser.parse_args(argv)

    with SessionLocal() as db:
        if args.command == "remove":
            print(f"Removed the load test's exam, problem and {remove(db)} accounts.")
            return 0
        try:
            exam, password = load(db, args.students, SandboxClient())
        except SandboxError as error:
            print(f"The sandbox isn't answering ({error}). Is it running?", file=sys.stderr)
            return 1
        if args.viva:
            exam.viva_marks = 10
            db.commit()
        last = roll_no(args.students)
        print(f'Started "{EXAM_TITLE}" (exam {exam.id}) for {ROLL_PREFIX}001 to {last}.')
        print(f"Teacher {TEACHER_EMAIL}; everyone's password is {password}")
        print("Now run, from the repo folder on the laptop:")
        print(
            f"  LOADTEST_PASSWORD={password} uvx --from locust==2.47.0 locust "
            f"-f loadtest/locustfile.py --headless -u {args.students + 1} -r {args.students + 1}"
            " --host http://localhost:8000 --run-time 4m --csv docs/results/loadtest"
        )
        print("Afterwards: docker compose exec api python -m app.seed remove")
    return 0


if __name__ == "__main__":
    sys.exit(main())
