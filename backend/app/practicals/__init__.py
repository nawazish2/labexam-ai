"""Ready-made practical papers, one per CSE lab subject, each with three questions the way a real
lab practical is set: DSA, OOP, DBMS, Computer Networks, Software Engineering and Operating Systems.

Every question is a problem with five versions the teacher wrote by hand (in these files), so
neighbouring seats get different versions of every question. A version is a statement, a
reference solution and its tests. Only the inputs are written here: the expected outputs are what
the reference solution prints for them, worked out when the paper is loaded, and the sandbox
then checks each solution against its own tests before any student can get it.

Load them with `python -m app.practicals load` (see __main__.py).
"""

import subprocess
import sys
from dataclasses import dataclass, field

from app import sql_runner
from app.models import Problem, TestCase, Variant


@dataclass
class Version:
    """One version of a question. The first `samples` inputs are shown to the student."""

    title: str
    statement: str
    solution: str
    inputs: list[str]
    # Spare inputs for the viva's "what does your code print for this?" question
    viva_inputs: list[str] = field(default_factory=list)
    samples: int = 1


@dataclass
class Question:
    """A problem of the paper: what it is about, its versions and how outputs are compared."""

    title: str
    versions: list[Version]
    # "python" or "sql": what the reference solutions are written in
    language: str = "python"
    # The teacher's own viva questions, for when the language model is slow or down
    fallbacks: list[tuple[str, str]] = field(default_factory=list)
    checker: str = "exact"
    tolerance: float = 0
    marks: int = 10


@dataclass
class Paper:
    # A short name, put before each problem's title: "DSA: Sorting"
    subject: str
    title: str
    # What students may answer the non-SQL questions in; SQL is added for an SQL question
    languages: list[str]
    questions: list[Question]
    duration_minutes: int = 120
    viva_marks: int = 10


class SolutionError(Exception):
    pass


def expected_output(language: str, solution: str, stdin: str) -> str:
    """What the reference solution prints for one input, run here, outside the sandbox: these
    are the teacher's own programs from this package."""
    if language == "sql":
        try:
            lines = sql_runner.run(stdin, solution)
        except Exception as error:  # noqa: BLE001 - any failure is the version's mistake
            raise SolutionError(f"the SQL solution failed: {error}") from error
        return "".join(f"{line}\n" for line in lines)
    run = subprocess.run(
        [sys.executable, "-I", "-c", solution],
        input=stdin,
        capture_output=True,
        text=True,
        timeout=10,
    )
    if run.returncode != 0:
        raise SolutionError(f"the solution failed: {run.stderr.strip()[-300:]}")
    if not run.stdout.strip():
        raise SolutionError("the solution printed nothing")
    return run.stdout


def papers() -> list[Paper]:
    """Every paper, in the order the teacher sees them."""
    from app.practicals import dbms, dsa, networks, oop, os_lab, se

    return [dsa.PAPER, oop.PAPER, dbms.PAPER, networks.PAPER, se.PAPER, os_lab.PAPER]


def problem_title(paper: Paper, question: Question) -> str:
    return f"{paper.subject}: {question.title}"


def make_problem(paper: Paper, question: Question, teacher_id: int | None) -> Problem:
    """The question as a problem with its five versions, every version approved (the teacher
    wrote them) and its tests' expected outputs worked out from its solution."""
    variants = []
    for number, version in enumerate(question.versions):
        tests = []
        for position, stdin in enumerate(version.inputs):
            try:
                expected = expected_output(question.language, version.solution, stdin)
            except (SolutionError, subprocess.TimeoutExpired) as error:
                raise SolutionError(
                    f"{problem_title(paper, question)} V{number}, test {position + 1}: {error}"
                ) from error
            tests.append(
                TestCase(
                    position=position,
                    input=stdin,
                    expected_output=expected,
                    sample=position < version.samples,
                )
            )
        variants.append(
            Variant(
                number=number,
                title=version.title,
                statement=version.statement,
                solution=version.solution,
                solution_language=question.language,
                viva_inputs=version.viva_inputs,
                tests=tests,
            )
        )
    return Problem(
        title=problem_title(paper, question),
        created_by=teacher_id,
        checker=question.checker,
        tolerance=question.tolerance,
        viva_fallbacks=[{"question": q, "answer": a} for q, a in question.fallbacks],
        variants=variants,
    )
