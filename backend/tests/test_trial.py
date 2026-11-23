import csv

import pytest

from app import trial
from app.models import (
    CopyCheck,
    CopyCheckStatus,
    DetectorScore,
    Exam,
    IntegrityEvent,
    SimilarityPair,
    utcnow,
)


def read(path) -> list[dict]:
    with path.open(newline="") as file:
        return list(csv.DictReader(file))


@pytest.fixture
def results(sqlite_db, scored, students, tmp_path):
    """The first student (2323501) handed in and took the viva; their answer is paired with
    the second student's by the copy check, scored by the detector, and they pasted once."""
    exam = sqlite_db.get(Exam, scored.exam_id)
    other = next(s for s in exam.sessions if s.student_id == students[1].id)
    check = CopyCheck(exam_id=exam.id, status=CopyCheckStatus.done, answers=2)
    check.pairs.append(
        SimilarityPair(first_id=scored.id, second_id=other.id, similarity=0.8, max_similarity=0.9)
    )
    sqlite_db.add_all(
        [
            check,
            DetectorScore(
                submission_id=scored.answers[0].submission_id,
                score=0.91,
                threshold=0.7,
                model="stub",
            ),
            IntegrityEvent(session_id=scored.id, kind="paste", chars=120, happened_at=utcnow()),
            IntegrityEvent(session_id=scored.id, kind="focus_lost", happened_at=utcnow()),
        ]
    )
    sqlite_db.commit()
    sheet = tmp_path / "scenarios.csv"
    sheet.write_text("roll_no,scenario\n2323501,planted\n2323502,Copy\n")
    trial.export(sqlite_db, [], tmp_path / "out", trial.read_scenarios(sheet))
    return tmp_path / "out"


def test_each_session_gets_a_row_with_marks_viva_and_flags(results, scored):
    rows = {row["roll_no"]: row for row in read(results / "sessions.csv")}

    assert len(rows) == 4
    first = rows["2323501"]
    assert first["scenario"] == "planted"
    assert (first["tests_passed"], first["tests_total"], first["test_marks"]) == ("2", "2", "10.0")
    assert [first[f"q{n}_score"] for n in (1, 2, 3)] == [
        str(q.score) for q in sorted(scored.viva, key=lambda q: q.position)
    ]
    assert first["viva_marks"] != "" and first["total"] != ""
    assert (first["ai_score"], first["ai_flagged"]) == ("0.91", "True")
    assert (first["copy_match"], first["copy_partner"], first["copy_flagged"]) == (
        "0.8",
        "2323502",
        "True",
    )
    assert (first["pastes"], first["pasted_chars"], first["left_window"]) == ("1", "120", "1")
    # The partner is flagged too; the two who never handed in have no answer and no flags
    assert rows["2323502"]["scenario"] == "copy" and rows["2323502"]["copy_flagged"] == "True"
    assert rows["2323503"]["scenario"] == "unlabelled"
    assert rows["2323503"]["tests_passed"] == "" and rows["2323503"]["copy_flagged"] == "False"


def test_the_summary_counts_flags_by_scenario(results):
    summary = {row["scenario"]: row for row in read(results / "summary.csv")}

    assert list(summary) == ["planted", "copy", "unlabelled"]
    assert summary["planted"]["sessions"] == "1"
    assert summary["planted"]["ai_flagged"] == "1"
    assert summary["planted"]["copy_flagged"] == "1"
    assert summary["planted"]["with_hints"] == "1"
    assert summary["unlabelled"]["sessions"] == "2"
    assert summary["unlabelled"]["any_check_flagged"] == "0"
    [pair] = read(results / "pairs.csv")
    assert (pair["first_roll_no"], pair["second_roll_no"], pair["similarity"]) == (
        "2323501",
        "2323502",
        "0.8",
    )


def test_a_scenario_sheet_with_a_bad_scenario_is_refused(tmp_path):
    sheet = tmp_path / "scenarios.csv"
    sheet.write_text("roll_no,scenario\n2323501,cheating\n")

    with pytest.raises(ValueError, match="line 2"):
        trial.read_scenarios(sheet)


def test_an_exam_column_tells_apart_one_roll_number_in_two_exams(tmp_path):
    sheet = tmp_path / "scenarios.csv"
    sheet.write_text("exam,roll_no,scenario\n4,tr01,honest\n5,TR01,planted\n")

    assert trial.read_scenarios(sheet) == {(4, "TR01"): "honest", (5, "TR01"): "planted"}


def test_asking_for_an_exam_that_does_not_exist_says_so(sqlite_db, tmp_path):
    with pytest.raises(ValueError, match="no started exam numbered 99"):
        trial.export(sqlite_db, [99], tmp_path, {})
