"""Loads the ready-made practical papers (see __init__.py), or removes them again:

    python -m app.practicals load                 all six papers, every student seated
    python -m app.practicals load --only dbms,os  just these (dsa, oop, dbms, cn, se, os)
    python -m app.practicals load --no-seats      leave the seating to the teacher
    python -m app.practicals remove               the papers' exams and problems

`load` makes, for the teacher (teacher@example.com unless --teacher says otherwise), one
problem per question with its five versions, checks every version's solution in the sandbox,
and makes one exam per paper with the students seated in roll-number order, six to a row. The
exams are left unstarted: the teacher starts them from the Exams page. Nothing else is touched:
other problems, exams and students stay as they are. Run `remove` before loading again.
"""

import argparse
import sys

from sqlalchemy import select
from sqlalchemy.orm import Session

from app import exams, grading
from app.auth import find_user
from app.db import SessionLocal
from app.models import (
    Exam,
    ExamQuestion,
    ExamSession,
    Problem,
    Role,
    SubmissionKind,
    User,
)
from app.practicals import Paper, SolutionError, make_problem, papers, problem_title
from app.sandbox import SandboxClient, SandboxError

# Load-test students are throwaway accounts (app/seed.py), never seated here
LOAD_TEST_DOMAIN = "@loadtest.example.com"
COLS = 6


def chosen(only: str | None) -> list[Paper]:
    every = papers()
    if not only:
        return every
    wanted = {name.strip().lower() for name in only.split(",")}
    unknown = wanted - {paper.subject.lower() for paper in every}
    if unknown:
        names = ", ".join(paper.subject.lower() for paper in every)
        raise SystemExit(f"No paper called {', '.join(sorted(unknown))}. Pick from {names}.")
    return [paper for paper in every if paper.subject.lower() in wanted]


def existing(
    db: Session, teacher: User, chosen_papers: list[Paper]
) -> tuple[list[Exam], list[Problem]]:
    titles = [paper.title for paper in chosen_papers]
    problem_titles = [problem_title(p, q) for p in chosen_papers for q in p.questions]
    problems = list(
        db.scalars(
            select(Problem).where(
                Problem.created_by == teacher.id, Problem.title.in_(problem_titles)
            )
        )
    )
    # The papers' exams, and any other exam set on their problems (such as app.demo's), which
    # would otherwise keep the problems from being deleted
    uses = select(ExamQuestion.exam_id).where(
        ExamQuestion.problem_id.in_([problem.id for problem in problems])
    )
    exams = db.scalars(
        select(Exam).where(
            Exam.created_by == teacher.id, Exam.title.in_(titles) | Exam.id.in_(uses)
        )
    )
    return list(exams), problems


def remove(db: Session, teacher: User, chosen_papers: list[Paper], force: bool) -> int:
    found, problems = existing(db, teacher, chosen_papers)
    started = [exam.title for exam in found if exam.started_at is not None]
    if started and not force:
        raise SystemExit(
            f"{', '.join(started)} has started, so removing it deletes students' answers and "
            "marks. Add --force if that is what you want."
        )
    for exam in found:
        db.delete(exam)
    db.flush()
    # Exams hold their problems, so the problems go after them
    for problem in problems:
        db.delete(problem)
    db.commit()
    db.expunge_all()
    return len(found)


def check(db: Session, problem: Problem, sandbox: SandboxClient) -> None:
    """Runs each version's solution against its tests here rather than in the worker, so the
    students can be seated at once."""
    for variant in problem.variants:
        run = grading.submit(
            db,
            variant,
            None,
            SubmissionKind.solution_check,
            variant.solution_language,
            variant.solution,
            queue=False,  # graded here, so the worker must not grade it too
        )
        db.commit()
        grading.grade(db, run.id, sandbox)
        db.refresh(run)
        if grading.check_state(run) != "passed":
            raise SystemExit(
                f"{problem.title} V{variant.number}'s solution failed its own tests in the "
                f"sandbox ({run.status}). Nothing is seated; run `remove` and report this."
            )


def students(db: Session) -> list[User]:
    found = db.scalars(
        select(User)
        .where(User.role == Role.student, User.roll_no.is_not(None))
        .order_by(User.roll_no)
    )
    return [user for user in found if not user.email.endswith(LOAD_TEST_DOMAIN)]


def load_paper(
    db: Session, paper: Paper, teacher: User, sandbox: SandboxClient, seated: list[User]
) -> Exam:
    problems = []
    for question in paper.questions:
        problem = make_problem(paper, question, teacher.id)
        db.add(problem)
        db.commit()
        print(f"  {problem.title}: checking {len(problem.variants)} versions in the sandbox")
        check(db, problem, sandbox)
        problems.append(problem)

    rows = max(1, -(-len(seated) // COLS))
    exam = Exam(
        title=paper.title,
        questions=[
            ExamQuestion(
                position=i, problem=problem, marks=question.marks, variant_offset=exams.new_offset()
            )
            for i, (problem, question) in enumerate(zip(problems, paper.questions, strict=True))
        ],
        duration_minutes=paper.duration_minutes,
        languages=paper.languages,
        rows=rows,
        cols=COLS,
        viva_marks=paper.viva_marks,
        created_by=teacher.id,
    )
    db.add(exam)
    db.flush()
    pools = [exams.variant_pool(db, problem) for problem in problems]
    for index, user in enumerate(seated):
        row, col = divmod(index, COLS)
        session = ExamSession(student=user, seat_row=row, seat_col=col)
        session.answers = exams.answers_for_seat(session, exam.questions, pools)
        exam.sessions.append(session)
    db.commit()
    return exam


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="python -m app.practicals", description=__doc__.split("\n")[0]
    )
    commands = parser.add_subparsers(dest="command", required=True)
    for name, text in (("load", "make the papers' problems and exams"), ("remove", "remove them")):
        command = commands.add_parser(name, help=text)
        command.add_argument("--only", help="comma-separated papers: dsa, oop, dbms, cn, se")
        command.add_argument("--teacher", default="teacher@example.com", help="whose they are")
        if name == "load":
            command.add_argument("--no-seats", action="store_true", help="seat nobody")
        else:
            command.add_argument("--force", action="store_true", help="even exams that started")
    args = parser.parse_args(argv)
    chosen_papers = chosen(args.only)

    with SessionLocal() as db:
        teacher = find_user(db, args.teacher)
        if teacher is None or teacher.role != Role.teacher:
            print(
                f"No teacher signs in with {args.teacher}. Make one first, for example with "
                "`python -m app.users demo`.",
                file=sys.stderr,
            )
            return 1
        if args.command == "remove":
            print(
                f"Removed {remove(db, teacher, chosen_papers, args.force)} exams "
                "and their problems."
            )
            return 0

        found, problems = existing(db, teacher, chosen_papers)
        if found or problems:
            print("These papers are loaded already. Run `python -m app.practicals remove` first.")
            return 1
        seated = [] if args.no_seats else students(db)
        if len(seated) > 26 * COLS:
            print(
                f"{len(seated)} students don't fit 26 rows of {COLS}; use --no-seats.",
                file=sys.stderr,
            )
            return 1
        try:
            for paper in chosen_papers:
                print(f"{paper.title}")
                exam = load_paper(db, paper, teacher, SandboxClient(), seated)
                print(
                    f"  exam {exam.id}: {len(exam.questions)} questions, "
                    f"{len(seated)} students seated"
                )
        except SolutionError as error:
            print(f"A version's own solution failed here: {error}", file=sys.stderr)
            return 1
        except SandboxError as error:
            print(f"The sandbox isn't answering ({error}). Is it running?", file=sys.stderr)
            return 1
    print("Done. Start an exam from the Exams page when the students are ready.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
