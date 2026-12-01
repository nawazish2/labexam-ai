"""The test round's questions and answers (app/round_answers.py) and the results endpoint it
reads (app/api/trial.py). The round itself runs against a live server: scripts/test-round.sh."""

import subprocess
import sys

import pytest

from app import round_answers as answers
from app import viva
from app.models import Exam

CODE_STYLES = ["honest", "honest_b", "planted", "copy"]


@pytest.mark.parametrize("k", answers.DIVISORS)
@pytest.mark.parametrize("style", CODE_STYLES)
def test_every_python_answer_passes_its_versions_tests(style, k):
    code = answers.answer("python", style, k)
    for test in answers.code_tests(k):
        ran = subprocess.run(
            [sys.executable, "-c", code], input=test["input"], capture_output=True, text=True
        )
        assert ran.stdout == test["expected_output"], (style, k, test["input"], ran.stderr)


@pytest.mark.parametrize("t", answers.THRESHOLDS)
@pytest.mark.parametrize("style", ["honest", "planted", "copy"])
def test_every_sql_answer_passes_its_versions_tests(style, t):
    query = answers.answer("sql", style, t)
    for test in answers.sql_tests(t):
        assert answers.run_sql(test["input"], query) == test["expected_output"]


def test_the_versions_differ_and_their_tests_tell_them_apart():
    for language in ("python", "sql"):
        original, versions = answers.problem(language, "RT1")
        assert len(versions) == 4 and original["viva_fallbacks"]
        hidden = [
            tuple(t["expected_output"] for t in v["tests"] if not t["sample"])
            for v in [original, *versions]
        ]
        assert len(set(hidden)) == 5, language
        assert all(any(t["sample"] for t in v["tests"]) for v in [original, *versions])


def test_the_number_is_read_back_from_the_statement():
    assert answers.number_in(answers.code_statement(7)) == 7
    assert answers.number_in(answers.sql_statement(160)) == 160
    with pytest.raises(ValueError):
        answers.number_in("Print hello.")


def test_fifteen_seats_and_every_copier_sits_next_to_an_honest_source():
    seats = [student for language in answers.SEATING.values() for student in language]
    assert len(seats) == 15
    assert {s.scenario for s in seats} == {"honest", "planted", "copy"}
    for language, row in answers.SEATING.items():
        for index, student in enumerate(row):
            if student.scenario == "copy":
                assert index > 0 and row[index - 1].style == "honest", language
        assert sum(s.speaks for s in row) == 1


@pytest.mark.parametrize("language", ["python", "sql"])
def test_predict_answers_honest_right_and_planted_wrong(language):
    number = 3 if language == "python" else 150
    stdin = (answers.CODE_VIVA_INPUTS if language == "python" else answers.SQL_VIVA_INPUTS)[0]
    code = answers.answer(language, "honest", number)
    output = answers.output_of(language, code, stdin, number)
    question = {"kind": "predict", "input": stdin}
    honest = answers.viva_answer(language, "honest", question, number, code)
    planted = answers.viva_answer(language, "planted", question, number, code)
    assert viva.predicted(honest, output)
    assert not viva.predicted(planted, output)


def test_planted_students_cant_explain_their_code():
    question = {"kind": "explain", "input": None}
    honest = answers.viva_answer("python", "honest", question, 4, "")
    planted = answers.viva_answer("python", "planted", question, 4, "")
    assert "% 4" in honest and "not fully sure" in planted


def test_the_results_endpoint_gives_the_exports_rows(as_teacher, sqlite_db, scored, students):
    exam = sqlite_db.get(Exam, scored.exam_id)
    body = {
        "exams": [exam.id],
        "scenarios": [{"roll_no": students[0].roll_no, "scenario": "planted", "exam": exam.id}],
    }
    response = as_teacher.post("/api/trial/results", json=body)

    assert response.status_code == 200
    results = response.json()
    rows = {row["roll_no"]: row for row in results["sessions"]}
    assert rows[students[0].roll_no]["scenario"] == "planted"
    assert rows[students[1].roll_no]["scenario"] == "unlabelled"
    assert rows[students[0].roll_no]["tests_passed"] == 2
    assert {row["scenario"] for row in results["summary"]} == {"planted", "unlabelled"}
    assert results["pairs"] == []


def test_the_results_endpoint_is_for_teachers_and_started_exams(
    as_teacher, simran, sqlite_db, scored
):
    assert as_teacher.post("/api/trial/results", json={"exams": [999]}).status_code == 404
    bad = {"scenarios": [{"roll_no": "1", "scenario": "guess"}]}
    assert as_teacher.post("/api/trial/results", json=bad).status_code == 422
    assert simran.post("/api/trial/results", json={}).status_code == 403
