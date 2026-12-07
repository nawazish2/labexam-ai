"""The ready-made practical papers (app/practicals): every version's solution runs on every one
of its tests, each paper is a valid three-question exam, and loading one seats the students so
neighbours differ on every question."""

import pytest
from fastapi import HTTPException
from sqlalchemy import func, select

from app import exams
from app.api.exams import check_languages
from app.models import Exam, Job, Problem, Variant
from app.practicals import expected_output, make_problem, papers
from app.practicals.__main__ import load_paper, remove
from app.sandbox import Batch
from tests.fakes import ran

PAPERS = papers()


class LocalSandbox:
    """Runs the teacher's own solutions here, as the real sandbox would."""

    def run_tests(self, language, source, inputs, *, time_limit_ms, memory_limit_mb, files=None):
        return Batch(
            compile_error=None,
            runs=[ran(expected_output(language, source, stdin)) for stdin in inputs],
        )


def test_six_papers_of_three_questions_with_five_versions_each():
    assert [paper.subject for paper in PAPERS] == ["DSA", "OOP", "DBMS", "CN", "SE", "OS"]
    for paper in PAPERS:
        assert len(paper.questions) == 3, paper.title
        for question in paper.questions:
            assert len(question.versions) == 5, question.title
            titles = [version.title for version in question.versions]
            assert len(set(titles)) == 5, titles
            for version in question.versions:
                # A sample to show and enough hidden tests to mark
                assert len(version.inputs) - version.samples >= 4, version.title
                assert version.viva_inputs, version.title
            assert len(question.fallbacks) >= 2


@pytest.mark.parametrize("paper", PAPERS, ids=lambda paper: paper.subject)
def test_every_solution_runs_on_its_tests(paper):
    for question in paper.questions:
        problem = make_problem(paper, question, None)
        for variant in problem.variants:
            outputs = [test.expected_output for test in variant.tests]
            assert all(output.strip() for output in outputs) or question.language == "sql"
            # The hidden tests don't all print the same thing, so a fixed answer can't pass
            hidden = [test.expected_output for test in variant.tests if not test.sample]
            assert len(set(hidden)) > 1, f"{problem.title} V{variant.number}"


def test_languages_fit_each_paper():
    for paper in PAPERS:
        problems = [make_problem(paper, question, None) for question in paper.questions]
        check_languages(problems, paper.languages)
    dbms = next(paper for paper in PAPERS if paper.subject == "DBMS")
    # SQL is mixed with a program in the DBMS paper only
    assert [q.language for q in dbms.questions] == ["sql", "sql", "python"]
    with pytest.raises(HTTPException):
        check_languages([make_problem(dbms, q, None) for q in dbms.questions], ["python"])


def test_loading_a_paper_seats_everyone_on_different_versions(sqlite_db, teacher, students):
    paper = next(paper for paper in PAPERS if paper.subject == "DBMS")
    exam = load_paper(sqlite_db, paper, teacher, LocalSandbox(), students)

    assert exam.started_at is None
    assert [q.problem.title for q in exam.questions] == [
        "DBMS: SQL: joins and grouping",
        "DBMS: SQL: subqueries and aggregates",
        "DBMS: Functional dependencies",
    ]
    assert exam.test_marks == 30
    for question in exam.questions:
        assert len(exams.variant_pool(sqlite_db, question.problem)) == 5
    # The solutions were graded here: a worker grading them at the same time could leave a
    # version "checking" while the seats are handed out, and that version would go unused
    assert sqlite_db.scalar(select(func.count()).select_from(Job)) == 0
    # Four students in one row: next to each other, each question's version differs
    seats = sorted(exam.sessions, key=lambda s: s.seat_col)
    for left, right in zip(seats, seats[1:], strict=False):
        for a, b in zip(left.answers, right.answers, strict=True):
            assert a.variant_id != b.variant_id

    assert remove(sqlite_db, teacher, [paper], force=False) == 1
    assert sqlite_db.scalar(select(func.count()).select_from(Exam)) == 0
    assert sqlite_db.scalar(select(func.count()).select_from(Problem)) == 0
    assert sqlite_db.scalar(select(func.count()).select_from(Variant)) == 0
