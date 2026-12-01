"""The team trial's results (issue #27): one row per student session with everything the
report needs, and a summary by scenario.

    python -m app.trial export                         every exam
    python -m app.trial export 4 5                     only these exams
    python -m app.trial export --scenarios /data/scenarios.csv

It writes, in /data/trial/ (or --out):

  sessions.csv   marks, each viva answer's score, the AI-code detector's score, the closest
                 copy-check match and the integrity hints of every session
  pairs.csv      every pair of answers the copy check matched, with both roll numbers
  summary.csv    the counts below, by scenario

The scenario sheet (Sharanjit's, issue #18) says what each session was meant to be: a CSV with
a `roll_no` column, a `scenario` column (honest, planted or copy) and, when the same roll
number sat more than one exam, an `exam` column with the exam's number. Without it every
session counts as "unlabelled". Copy the sheet in first with
`docker compose cp scenarios.csv api:/data/scenarios.csv`, and the results out after with
`docker compose cp api:/data/trial ./trial-results`.

A session is "low viva" when its viva earned less than half the viva marks, "AI flagged" when
the detector's score reached its threshold, and "copy flagged" when its closest copy-check
match reached --copy-at (50 % by default, as on the Copy check tab). None of these change
anyone's marks; they are what the report compares with the scenario.

On a server with no shell to run this in (a deployed one), a teacher gets the same rows from
POST /api/trial/results, which is how `python -m app.rounds` collects a test round's results.
"""

import argparse
import csv
import sys
from collections import defaultdict
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app import viva
from app.db import SessionLocal
from app.exams import as_utc, seat_label
from app.models import (
    Answer,
    CopyCheck,
    CopyCheckStatus,
    Exam,
    ExamSession,
    IntegrityEvent,
    SimilarityPair,
    Submission,
)

OUT = Path("/data/trial")
SCENARIOS = ("honest", "planted", "copy")
UNLABELLED = "unlabelled"
QUESTIONS = 3  # viva questions a session gets; the columns for each are numbered


def minutes(start, end) -> float | str:
    if start is None or end is None:
        return ""
    return round((as_utc(end) - as_utc(start)).total_seconds() / 60, 1)


def number(value: float | None) -> float | str:
    return "" if value is None else round(value, 3)


def read_scenarios(path: Path) -> dict[tuple[int | None, str], str]:
    """(exam number or None, roll number) to scenario, from the scenario sheet."""
    with path.open(newline="", encoding="utf-8-sig") as file:
        rows = list(csv.DictReader(file))
    if not rows or not {"roll_no", "scenario"} <= set(rows[0]):
        raise ValueError(f"{path} needs roll_no and scenario columns")
    return scenarios_from(rows, str(path))


def scenarios_from(rows: Iterable[dict], where: str = "the scenario sheet") -> dict:
    """The same, from rows with roll_no, scenario and maybe exam (a CSV's or the API's)."""
    found = {}
    for line, row in enumerate(rows, start=2):
        scenario = str(row["scenario"]).strip().lower()
        if scenario not in SCENARIOS:
            raise ValueError(f"{where} line {line}: scenario must be one of {', '.join(SCENARIOS)}")
        exam = str(row.get("exam") or "").strip()
        found[(int(exam) if exam else None, str(row["roll_no"]).strip().upper())] = scenario
    return found


@dataclass
class Copy:
    match: float
    partner: str


def closest_copies(db: Session, exam_ids: Sequence[int]) -> tuple[dict[int, Copy], list[dict]]:
    """Each session's closest match in its exam's finished copy check, and every pair."""
    pairs = db.scalars(
        select(SimilarityPair)
        .join(CopyCheck)
        .where(CopyCheck.exam_id.in_(exam_ids), CopyCheck.status == CopyCheckStatus.done)
        .options(selectinload(SimilarityPair.first), selectinload(SimilarityPair.second))
    ).all()
    closest: dict[int, Copy] = {}
    rows = []
    for pair in pairs:
        first, second = pair.first.session, pair.second.session
        for one, other in ((first, second), (second, first)):
            if one.id not in closest or pair.similarity > closest[one.id].match:
                closest[one.id] = Copy(pair.similarity, other.student.roll_no or other.student.name)
        rows.append(
            {
                "exam": first.exam_id,
                "question": pair.first.question.label,
                "first_roll_no": first.student.roll_no,
                "second_roll_no": second.student.roll_no,
                "similarity": round(pair.similarity, 3),
                "max_similarity": round(pair.max_similarity, 3),
            }
        )
    return closest, rows


def hints(db: Session, session_ids: Sequence[int]) -> dict[int, dict[str, int]]:
    counted: dict[int, dict[str, int]] = defaultdict(lambda: defaultdict(int))
    for event in db.scalars(
        select(IntegrityEvent).where(IntegrityEvent.session_id.in_(session_ids))
    ):
        counted[event.session_id][event.kind] += 1
        if event.kind == "paste":
            counted[event.session_id]["pasted_chars"] += event.chars or 0
    return counted


def session_rows(
    db: Session,
    exams: Iterable[Exam],
    scenarios: dict[tuple[int | None, str], str],
    copies: dict[int, Copy],
    copy_at: float,
) -> list[dict]:
    sessions = [session for exam in exams for session in exam.sessions]
    ids = [session.id for session in sessions]
    counted = hints(db, ids)
    rows = []
    for session in sorted(sessions, key=lambda s: (s.exam_id, s.seat_row, s.seat_col)):
        exam, student = session.exam, session.student
        graded = [answer.submission for answer in session.handed_in]
        roll = student.roll_no or ""
        scenario = scenarios.get((exam.id, roll.upper())) or scenarios.get(
            (None, roll.upper()), UNLABELLED
        )
        marks = viva.marks(session)
        scores = [answer.detection for answer in graded if answer.detection is not None]
        detection = max(scores, key=lambda score: score.score, default=None)
        copy = copies.get(session.id)
        events = counted[session.id]
        row = {
            "exam": exam.id,
            "exam_title": exam.title,
            "seat": seat_label(session.seat_row, session.seat_col),
            "roll_no": roll,
            "name": student.name,
            "scenario": scenario,
            # Q1's version, Q2's version, ...
            "version": " ".join(f"V{answer.variant.number}" for answer in session.answers),
            "language": " ".join(
                dict.fromkeys(answer.language for answer in session.answers if answer.language)
            ),
            "state": session.state.value,
            "auto_submitted": session.auto_submitted,
            "minutes_coding": minutes(session.started_at, session.submitted_at),
            # Over every question's hidden tests
            "tests_passed": sum(answer.passed or 0 for answer in graded) if graded else "",
            "tests_total": sum(answer.total or 0 for answer in graded) if graded else "",
            "answer_status": " ".join(answer.status.value for answer in graded),
            "test_marks": number(marks.tests),
            "viva_marks": number(marks.viva),
            "total": number(marks.total),
            "out_of": marks.out_of,
            "signed_off": number(session.final_marks),
            "viva_minutes": minutes(session.viva_ready_at, session.viva_finished_at),
        }
        questions = sorted(session.viva, key=lambda q: q.position)
        for n in range(QUESTIONS):
            question = questions[n] if n < len(questions) else None
            row[f"q{n + 1}_kind"] = question.kind.value if question else ""
            row[f"q{n + 1}_score"] = number(question.score) if question else ""
            row[f"q{n + 1}_by"] = (
                (question.scored_by.value if question.scored_by else "") if question else ""
            )
            row[f"q{n + 1}_mode"] = (question.answer_mode or "") if question else ""
        row |= {
            "needs_review": sum(q.needs_review and q.score is None for q in questions),
            # Only for a student who had a viva: no answer handed in means no viva to fail
            "low_viva": viva.has_viva(session)
            and marks.viva is not None
            and marks.viva < exam.viva_marks / 2,
            "ai_score": number(detection.score) if detection else "",
            "ai_flagged": any(score.flagged for score in scores) if scores else "",
            "copy_match": number(copy.match) if copy else "",
            "copy_partner": copy.partner if copy else "",
            "copy_flagged": bool(copy and copy.match >= copy_at),
            "pastes": events["paste"],
            "pasted_chars": events["pasted_chars"],
            "left_window": events["focus_lost"],
            "fullscreen_exits": events["fullscreen_exit"],
            "went_offline": events["offline"],
        }
        rows.append(row)
    return rows


def summarise(rows: list[dict]) -> list[dict]:
    """Per scenario: how many sessions, average marks and how many each check flagged."""
    groups: dict[str, list[dict]] = defaultdict(list)
    for row in rows:
        groups[row["scenario"]].append(row)
    order = [*SCENARIOS, UNLABELLED]
    summary = []
    for scenario in sorted(groups, key=order.index):
        group = groups[scenario]

        def mean(field: str, group=group) -> float | str:
            values = [row[field] / row["out_of"] for row in group if row[field] != ""]
            return round(100 * sum(values) / len(values), 1) if values else ""

        def flagged(field: str, group=group) -> int:
            return sum(row[field] is True for row in group)

        summary.append(
            {
                "scenario": scenario,
                "sessions": len(group),
                "mean_tests_pct_of_total": mean("test_marks"),
                "mean_viva_pct_of_total": mean("viva_marks"),
                "low_viva": flagged("low_viva"),
                "ai_flagged": flagged("ai_flagged"),
                "ai_scored": sum(row["ai_score"] != "" for row in group),
                "copy_flagged": flagged("copy_flagged"),
                "any_check_flagged": sum(
                    any(row[f] is True for f in ("low_viva", "ai_flagged", "copy_flagged"))
                    for row in group
                ),
                "with_hints": sum(bool(row["pastes"] or row["left_window"]) for row in group),
            }
        )
    return summary


def write(path: Path, rows: list[dict], header: Sequence[str] | None = None) -> None:
    with path.open("w", newline="", encoding="utf-8") as file:
        fields = list(rows[0]) if rows else list(header or [])
        writer = csv.DictWriter(file, fieldnames=fields)
        writer.writeheader()
        for row in rows:
            # A spreadsheet would run a cell that starts with = + - @ as a formula
            writer.writerow(
                {
                    key: f"'{value}"
                    if isinstance(value, str) and value[:1] in ("=", "+", "-", "@")
                    else value
                    for key, value in row.items()
                }
            )


@dataclass
class Results:
    sessions: list[dict]
    pairs: list[dict]
    summary: list[dict]


def collect(
    db: Session,
    exam_ids: Sequence[int],
    scenarios: dict[tuple[int | None, str], str],
    copy_at: float = 0.5,
) -> Results:
    """Every started exam's rows (or only these exams'), as the three CSV files hold them."""
    query = select(Exam).where(Exam.started_at.is_not(None)).order_by(Exam.id)
    if exam_ids:
        query = query.where(Exam.id.in_(exam_ids))
    exams = db.scalars(
        query.options(
            selectinload(Exam.sessions).selectinload(ExamSession.viva),
            selectinload(Exam.sessions)
            .selectinload(ExamSession.answers)
            .selectinload(Answer.submission)
            .selectinload(Submission.detection),
        )
    ).all()
    if exam_ids and (missing := set(exam_ids) - {exam.id for exam in exams}):
        raise ValueError(f"no started exam numbered {', '.join(map(str, sorted(missing)))}")
    copies, pairs = closest_copies(db, [exam.id for exam in exams])
    rows = session_rows(db, exams, scenarios, copies, copy_at)
    return Results(sessions=rows, pairs=pairs, summary=summarise(rows))


PAIR_COLUMNS = [
    "exam",
    "question",
    "first_roll_no",
    "second_roll_no",
    "similarity",
    "max_similarity",
]


def write_all(out: Path, results: Results) -> None:
    out.mkdir(parents=True, exist_ok=True)
    write(out / "sessions.csv", results.sessions)
    write(out / "pairs.csv", results.pairs, PAIR_COLUMNS)
    write(out / "summary.csv", results.summary, ["scenario"])


def export(
    db: Session,
    exam_ids: Sequence[int],
    out: Path,
    scenarios: dict[tuple[int | None, str], str],
    copy_at: float = 0.5,
) -> list[dict]:
    results = collect(db, exam_ids, scenarios, copy_at)
    write_all(out, results)
    return results.summary


def print_summary(summary: list[dict]) -> None:
    print(f"{'scenario':<11}{'sessions':>9}{'low viva':>10}{'AI flag':>9}{'copy flag':>11}")
    for row in summary:
        print(
            f"{row['scenario']:<11}{row['sessions']:>9}{row['low_viva']:>10}"
            f"{row['ai_flagged']:>9}{row['copy_flagged']:>11}"
        )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    commands = parser.add_subparsers(dest="command", required=True)
    run = commands.add_parser("export", help="write the trial's results as CSV files")
    run.add_argument("exams", nargs="*", type=int, help="exam numbers (default: every exam)")
    run.add_argument("--scenarios", type=Path, help="the scenario sheet (CSV)")
    run.add_argument("--out", type=Path, default=OUT)
    run.add_argument(
        "--copy-at", type=float, default=0.5, help="copy match that counts as flagged (0 to 1)"
    )
    args = parser.parse_args(argv)
    try:
        scenarios = read_scenarios(args.scenarios) if args.scenarios else {}
        with SessionLocal() as db:
            summary = export(db, args.exams, args.out, scenarios, args.copy_at)
    except (OSError, ValueError) as error:
        print(f"Couldn't export: {error}", file=sys.stderr)
        return 1
    sessions = sum(row["sessions"] for row in summary)
    print(f"Wrote {sessions} sessions to {args.out}/sessions.csv, pairs.csv and summary.csv\n")
    if summary:
        print_summary(summary)
    return 0


if __name__ == "__main__":
    sys.exit(main())
