"""SQL for DBMS labs: the runner the sandbox uses, variants on the same tables, and exams."""

import subprocess
import sys
from pathlib import Path

import pytest
from sqlalchemy import select

from app import sql_runner, variants
from app.models import Problem, TestCase, Variant, VariantAttempt
from app.sandbox import Batch, RunResult
from app.variants import measure
from tests.fakes import FakeLLM

STAFF = """
CREATE TABLE staff (name TEXT, dept TEXT, salary INT, boss TEXT);
INSERT INTO staff VALUES ('Asha', 'CSE', 50000, NULL), ('Ravi', 'ECE', 42000, 'Asha'),
  ('Meena', 'CSE', 61000, 'Asha'), ('Kabir', 'ME', 38000, 'Ravi');
"""
SMALL = """
CREATE TABLE staff (name TEXT, dept TEXT, salary INT, boss TEXT);
INSERT INTO staff VALUES ('Zoya', 'CSE', 30000, NULL), ('Ali', 'CSE', 30500, 'Zoya');
"""
TOTALS = "SELECT dept, SUM(salary) FROM staff GROUP BY dept;"


def test_rows_print_one_per_line_and_sort_without_order_by():
    assert sql_runner.run(STAFF, TOTALS) == ["CSE | 111000", "ECE | 42000", "ME | 38000"]
    by_pay = "SELECT name FROM staff ORDER BY salary DESC;"
    assert sql_runner.run(STAFF, by_pay) == ["Meena", "Asha", "Ravi", "Kabir"]


def test_order_by_inside_a_string_or_comment_does_not_count():
    query = "SELECT name, 'order by' FROM staff WHERE dept = 'CSE' -- order by name\n;"
    assert sql_runner.run(STAFF, query) == ["Asha | order by", "Meena | order by"]


@pytest.mark.parametrize(
    "query",
    [
        "SELECT name FROM staff WHERE salary IN (SELECT salary FROM staff ORDER BY salary DESC);",
        "SELECT name FROM (SELECT * FROM staff ORDER BY salary DESC);",
        "SELECT name FROM staff WHERE salary > (SELECT MIN(salary) FROM staff) OR 1 = 1;",
        "WITH s AS (SELECT name FROM staff ORDER BY name DESC) SELECT name FROM s;",
    ],
)
def test_only_the_outer_query_ordering_its_rows_stops_the_sort(query):
    assert sql_runner.run(STAFF, query) == ["Asha", "Kabir", "Meena", "Ravi"]
    ordered = "SELECT name, RANK() OVER (ORDER BY salary) FROM staff ORDER BY (salary) DESC;"
    assert sql_runner.run(STAFF, ordered) == ["Meena | 4", "Asha | 3", "Ravi | 2", "Kabir | 1"]


def test_values_print_the_same_whatever_their_type():
    query = "SELECT boss, salary / 4.0, 0.1 + 0.2, 6 / 3.0 FROM staff WHERE name = 'Asha';"
    assert sql_runner.run(STAFF, query) == ["NULL | 12500 | 0.3 | 2"]


def test_several_statements_and_semicolons_in_strings():
    query = (
        "UPDATE staff SET salary = salary + 1000 WHERE dept = 'CSE';\n"
        "INSERT INTO staff VALUES ('A;B', 'IT', 1, NULL);\n"
        "SELECT name, salary FROM staff WHERE dept IN ('CSE', 'IT')"  # no ; at the end
    )
    assert sql_runner.run(STAFF, query) == ["A;B | 1", "Asha | 51000", "Meena | 62000"]


def test_a_wrong_query_is_the_students_error_but_a_broken_database_is_not():
    with pytest.raises(sql_runner.sqlite3.Error):
        sql_runner.run(STAFF, "SELECT pay FROM staff;")
    with pytest.raises(SystemExit, match="database script failed"):
        sql_runner.run("CREATE TABLE (;", "SELECT 1;")


def test_the_runner_reads_main_sql_and_the_database_from_stdin(tmp_path):
    (tmp_path / "main.sql").write_text(TOTALS)
    runner = Path(sql_runner.__file__)

    done = subprocess.run(
        [sys.executable, "-I", str(runner)],
        input=STAFF,
        capture_output=True,
        text=True,
        cwd=tmp_path,
    )
    assert (done.returncode, done.stdout) == (0, "CSE | 111000\nECE | 42000\nME | 38000\n")

    (tmp_path / "main.sql").write_text("SELEC name FROM staff;")
    failed = subprocess.run(
        [sys.executable, "-I", str(runner)],
        input=STAFF,
        capture_output=True,
        text=True,
        cwd=tmp_path,
    )
    assert failed.returncode == 1 and failed.stderr.startswith('SQL error: near "SELEC"')


def test_measuring_sql_counts_clauses_not_formatting():
    simple = measure("sql", "SELECT name FROM staff;")
    tidy = measure("sql", "SELECT dept, COUNT(*)\nFROM staff\nWHERE salary > 40000\nGROUP BY dept;")
    squashed = measure("sql", "select dept,count(*) from staff where salary>40000 group by dept")
    nested = measure(
        "sql",
        "SELECT name FROM staff WHERE salary > (SELECT AVG(salary) FROM staff) -- WHERE\n",
    )

    assert simple.complexity == 1
    assert tidy.complexity == 3 and tidy.tokens == squashed.tokens + 1  # the ;
    assert nested.complexity == 3  # WHERE and the subquery; the comment doesn't count


class SqlSandbox:
    """Runs SQL with the real runner, in this process."""

    def __init__(self) -> None:
        self.calls: list[dict] = []

    def run_tests(
        self, language, source, inputs, *, time_limit_ms, memory_limit_mb, files=None
    ) -> Batch:
        self.calls.append({"language": language, "source": source, "inputs": list(inputs)})
        runs = []
        for stdin in inputs:
            try:
                stdout, status, stderr = (
                    "".join(f"{line}\n" for line in sql_runner.run(stdin, source)),
                    "Accepted",
                    "",
                )
            except sql_runner.sqlite3.Error as error:
                stdout, status, stderr = "", "Nonzero Exit Status", f"SQL error: {error}"
            runs.append(RunResult(status, stdout, stderr, 0 if stderr == "" else 1, 3, 1024))
        return Batch(compile_error=None, runs=runs)


@pytest.fixture
def sql_problem(sqlite_db, teacher) -> Problem:
    """Department totals, on two databases: one shown as a sample, one hidden."""
    original = Variant(
        number=0,
        statement="Show each department with the total salary paid in it.",
        solution=TOTALS,
        solution_language="sql",
        tests=[
            TestCase(
                position=0,
                input=STAFF,
                expected_output="CSE | 111000\nECE | 42000\nME | 38000\n",
                sample=True,
            ),
            TestCase(position=1, input=SMALL, expected_output="CSE | 60500\n"),
        ],
    )
    problem = Problem(title="Department totals", created_by=teacher.id, variants=[original])
    sqlite_db.add(problem)
    sqlite_db.commit()
    return problem


def sql_answer(solution: str, title="Department head counts") -> dict:
    return {
        "title": title,
        "statement": "Show each department with how many staff work in it.",
        "solution": solution,
    }


def test_an_sql_variant_keeps_the_databases_and_takes_its_outputs_from_its_query(
    sqlite_db, sql_problem
):
    sandbox = SqlSandbox()

    variants.generate(
        sqlite_db,
        sql_problem.id,
        sandbox,
        FakeLLM(sql_answer("SELECT dept, COUNT(*) FROM staff GROUP BY dept;")),
    )

    new = sql_problem.variants[-1]
    assert (new.number, new.solution_language, new.approved) == (1, "sql", False)
    assert [(test.input, test.expected_output, test.sample) for test in new.tests] == [
        (STAFF, "CSE | 2\nECE | 1\nME | 1\n", True),
        (SMALL, "CSE | 2\n", False),
    ]
    assert sandbox.calls[0]["inputs"] == [STAFF, SMALL]


@pytest.mark.parametrize(
    ("query", "reason"),
    [
        (
            "SELECT dept, SUM(pay) FROM staff GROUP BY dept;",
            "its query failed on test 1: SQL error",
        ),
        ("SELECT dept, COUNT(*) FROM staff WHERE salary > 99999 GROUP BY dept;", "returns no rows"),
        ("SELECT dept, SUM(salary) AS total FROM staff GROUP BY dept;", "the same question"),
    ],
)
def test_unusable_sql_variants_are_rejected(sqlite_db, sql_problem, query, reason):
    llm = FakeLLM(*[sql_answer(query, title=f"Try {n}") for n in range(3)])

    with pytest.raises(variants.JobFailed):
        variants.generate(sqlite_db, sql_problem.id, SqlSandbox(), llm)

    attempts = sqlite_db.scalars(
        select(VariantAttempt).where(VariantAttempt.problem_id == sql_problem.id)
    ).all()
    assert len(attempts) == 3 and reason in attempts[0].reason
    assert len(sql_problem.variants) == 1


def test_an_sql_variant_that_returns_what_another_variant_does_is_rejected(sqlite_db, sql_problem):
    counts = "SELECT dept, COUNT(*) FROM staff GROUP BY dept;"
    variants.generate(sqlite_db, sql_problem.id, SqlSandbox(), FakeLLM(sql_answer(counts)))
    reworded = {
        **sql_answer("SELECT dept, COUNT(name) FROM staff GROUP BY dept;", title="Again"),
        "statement": "For every department, list its size.",
    }

    with pytest.raises(variants.JobFailed, match="exactly what V1's does"):
        variants.generate(sqlite_db, sql_problem.id, SqlSandbox(), FakeLLM(*[reworded] * 3))


def sql_exam(problem_id: int, languages: list[str]) -> dict:
    return {
        "title": "DBMS Lab",
        "questions": [{"problem_id": problem_id}],
        "duration_minutes": 60,
        "languages": languages,
    }


def test_an_sql_problem_is_answered_in_sql_only(as_teacher, sql_problem, variant):
    assert as_teacher.post("/api/exams", json=sql_exam(sql_problem.id, ["sql"])).status_code == 201
    for problem_id, languages in (
        (sql_problem.id, ["python"]),
        (sql_problem.id, ["sql", "python"]),
        (variant.problem_id, ["sql"]),
    ):
        refused = as_teacher.post("/api/exams", json=sql_exam(problem_id, languages))
        assert refused.status_code == 422, (problem_id, languages)


def test_every_version_of_an_sql_problem_is_sql_and_no_other_version_is(
    as_teacher, sqlite_db, sql_problem, variant
):
    version = {"title": "Head counts", "statement": "Count the staff in each department."}
    sql_version = {**version, "solution": "SELECT COUNT(*) FROM staff;", "solution_language": "sql"}
    tests = [
        {"input": STAFF, "expected_output": "4\n", "sample": True},
        {"input": SMALL, "expected_output": "2\n"},
    ]
    in_python = {
        **sql_version,
        "solution": "print(4)",
        "solution_language": "python",
        "tests": tests,
    }
    added = as_teacher.post(
        f"/api/problems/{sql_problem.id}/variants", json={**sql_version, "tests": tests}
    )
    assert added.status_code == 201, added.text
    new_id = max(v["id"] for v in added.json()["variants"])

    for path, body in (
        (f"/api/problems/{sql_problem.id}/variants", in_python),
        (f"/api/problems/{variant.problem_id}/variants", {**sql_version, "tests": tests}),
    ):
        assert as_teacher.post(path, json=body).status_code == 422, path
    edit = as_teacher.put(f"/api/problems/{sql_problem.id}/variants/{new_id}", json=in_python)
    assert edit.status_code == 422


def test_a_problem_with_versions_stays_sql_or_not(as_teacher, sqlite_db, sql_problem):
    body = {
        "title": "Totals",
        "statement": "Print the sum.",
        "solution": "print(5)",
        "solution_language": "python",
        "tests": [
            {"input": "", "expected_output": "5\n", "sample": True},
            {"input": "", "expected_output": "5\n"},
        ],
    }
    assert as_teacher.post("/api/exams", json=sql_exam(sql_problem.id, ["sql"])).status_code == 201
    refused = as_teacher.put(f"/api/problems/{sql_problem.id}", json=body)
    assert refused.status_code == 422 and "new problem" in refused.text
