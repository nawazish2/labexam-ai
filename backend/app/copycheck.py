"""The copy check: JPlag compares every pair of answers to the same question and the teacher
sees the pairs that look alike, side by side with the matching lines marked. Like the other
hints it never changes marks: short lab programs often look alike, and the viva decides.

JPlag (a Java program, in the backend image at /opt/jplag) compares the structure of the code,
not its text, so renamed variables and moved blank lines don't hide a copy. It only compares
answers to the same question in the same language. The worker runs the check once every
student of an exam has handed in, and the teacher can run it again from the Copy check tab.

    python -m app.copycheck     # check that JPlag runs and catches a renamed copy
"""

import json
import re
import subprocess
import sys
import tempfile
import zipfile
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from app import exams, jobs
from app.config import get_settings
from app.models import (
    Answer,
    CopyCheck,
    CopyCheckStatus,
    Exam,
    JobKind,
    SessionState,
    SimilarityPair,
    utcnow,
)

# JPlag's name for each lab language. SQL has no parser of its own, so it is compared word
# by word (lower-cased, so keyword case doesn't matter).
JPLAG_LANGUAGES = {"c": "c", "cpp": "cpp", "java": "java", "python": "python3", "sql": "text"}
FILE_NAMES = {
    "c": "main.c",
    "cpp": "main.cpp",
    "java": "Main.java",
    "python": "main.py",
    "sql": "query.sql",
}
# The shortest run of matching tokens that counts. JPlag's defaults (9 to 12) suit long
# assignments; lab answers are 10 to 40 lines, and a whole short Python program can be under
# 12 tokens, so an exact copy would score 0.
MIN_TOKENS = {"c": 8, "cpp": 8, "java": 8, "python": 6, "sql": 4}
# Pairs at or above this similarity are kept; the page decides which to flag
KEEP_FROM = 0.3
TIMEOUT_SECONDS = 300

SKIP_REASONS = {
    "TOO_SMALL": "Too short to compare",
    "CANNOT_PARSE": "Couldn't be read as code",
}


@dataclass
class Found:
    """What JPlag found in the answers of one language."""

    pairs: list[tuple[str, str, float, float, list[list[int]]]] = field(default_factory=list)
    # Answer name to why it couldn't be compared
    skipped: dict[str, str] = field(default_factory=dict)


def jplag(language: str, sources: dict[str, str]) -> Found:
    """Runs JPlag on answers in one language, named by any short id. Raises JobFailed if JPlag
    can't run at all."""
    jar = get_settings().jplag_jar
    if not Path(jar).is_file():
        raise jobs.JobFailed(f"JPlag isn't installed (looked for {jar}).")
    file_name = FILE_NAMES[language]
    with tempfile.TemporaryDirectory(prefix="copycheck-") as work:
        root = Path(work) / "answers"
        for name, source in sources.items():
            (root / name).mkdir(parents=True)
            text = source.lower() if language == "sql" else source
            (root / name / file_name).write_text(text, encoding="utf-8")
        result = Path(work) / "result.jplag"
        command = [
            "java",
            # Enough for a class of 60; the laptop runs the exam's other services too
            "-Xmx768m",
            "-jar",
            jar,
            "--mode=RUN",
            f"--language={JPLAG_LANGUAGES[language]}",
            f"--min-tokens={MIN_TOKENS[language]}",
            f"--suffixes={Path(file_name).suffix}",
            f"--similarity-threshold={KEEP_FROM}",
            "--shown-comparisons=-1",
            "--cluster-skip",
            "--overwrite",
            "--log-level=ERROR",
            f"--result-file={result}",
            str(root),
        ]
        try:
            run = subprocess.run(
                command, capture_output=True, text=True, timeout=TIMEOUT_SECONDS, cwd=work
            )
        except FileNotFoundError as error:
            raise jobs.JobFailed("Java isn't installed, so JPlag can't run.") from error
        except subprocess.TimeoutExpired as error:
            raise jobs.JobFailed(f"JPlag took longer than {TIMEOUT_SECONDS} s.") from error
        log = run.stdout + run.stderr
        if not result.is_file():
            if "Not enough valid submissions" in log:
                # Fewer than two answers could be read: nothing to compare
                return Found(skipped=skipped_from_log(log, set(sources)))
            last = [line for line in log.splitlines() if "ERROR" in line][-1:]
            raise jobs.JobFailed(f"JPlag failed: {last[0] if last else log[-500:]}")
        return read_result(result)


def skipped_from_log(log: str, names: set[str]) -> dict[str, str]:
    """Which answers JPlag couldn't use, from its log, when it stopped without a result."""
    skipped = {}
    for name in names:
        if re.search(rf"Submission {re.escape(name)} contains \d+ tokens", log):
            skipped[name] = SKIP_REASONS["TOO_SMALL"]
        elif re.search(rf'(in \S*/{re.escape(name)}/|submission "{re.escape(name)}")', log):
            skipped[name] = SKIP_REASONS["CANNOT_PARSE"]
    if "found 0 valid submissions" in log:
        # None could be read, whether or not the log names them
        skipped |= {name: SKIP_REASONS["CANNOT_PARSE"] for name in names if name not in skipped}
    return skipped


def read_result(path: Path) -> Found:
    """The pairs and the answers JPlag skipped, from its result file (a zip of JSON files)."""
    found = Found()
    with zipfile.ZipFile(path) as result:
        names = set(result.namelist())
        info = json.loads(result.read("runInformation.json"))
        for failed in info.get("failedSubmissions", []):
            state = failed.get("submissionState", "")
            found.skipped[failed["submissionId"]] = SKIP_REASONS.get(
                state, SKIP_REASONS["CANNOT_PARSE"]
            )
        for top in json.loads(result.read("topComparisons.json")):
            first, second = top["firstSubmission"], top["secondSubmission"]
            similarity = top["similarities"]["AVG"]
            if similarity < KEEP_FROM:
                continue
            detail = f"comparisons/{first}-{second}.json"
            if detail not in names:
                detail = f"comparisons/{second}-{first}.json"
            matches = []
            if detail in names:
                comparison = json.loads(result.read(detail))
                swapped = comparison.get("firstSubmissionId") != first
                for match in comparison.get("matches", []):
                    a = [match["startInFirst"]["line"], match["endInFirst"]["line"]]
                    b = [match["startInSecond"]["line"], match["endInSecond"]["line"]]
                    matches.append(b + a if swapped else a + b)
            matches.sort()
            found.pairs.append((first, second, similarity, top["similarities"]["MAX"], matches))
    return found


def answered(exam: Exam) -> list[Answer]:
    """The answers handed in with code, for every question."""
    return [
        answer
        for session in exam.sessions
        for answer in session.handed_in
        if answer.submission.source.strip()
    ]


def group(answer: Answer) -> tuple[int, str]:
    """Answers are compared with others to the same question in the same language."""
    return answer.question.position, answer.submission.language


def run(db: Session, check_id: int) -> None:
    """The worker's job: compares the exam's answers, question by question and language by
    language."""
    check = db.get(CopyCheck, check_id)
    if check is None:
        return
    check.status = CopyCheckStatus.running
    check.pairs.clear()
    db.commit()

    groups: dict[tuple[int, str], dict[str, Answer]] = defaultdict(dict)
    for answer in answered(db.get(Exam, check.exam_id)):
        groups[group(answer)][str(answer.id)] = answer
    skipped: list[dict] = []
    for (_, language), answers in sorted(groups.items()):
        if len(answers) < 2:
            # Nothing to compare it with; not worth listing as a problem
            continue
        found = jplag(language, {name: a.submission.source for name, a in answers.items()})
        for name, reason in found.skipped.items():
            skipped.append({"answer_id": int(name), "reason": reason})
        for first, second, similarity, max_similarity, matches in found.pairs:
            check.pairs.append(
                SimilarityPair(
                    first_id=int(first),
                    second_id=int(second),
                    similarity=round(similarity, 4),
                    max_similarity=round(max_similarity, 4),
                    matches=matches,
                )
            )
    check.answers = sum(len(answers) for answers in groups.values())
    check.skipped = sorted(skipped, key=lambda item: item["answer_id"])
    check.status = CopyCheckStatus.done
    check.error = None
    check.finished_at = utcnow()
    db.commit()


def gave_up(db: Session, check_id: int, error: str) -> None:
    check = db.get(CopyCheck, check_id)
    if check is not None:
        check.status = CopyCheckStatus.failed
        check.error = error
        check.finished_at = utcnow()
        db.commit()


def queue(db: Session, exam: Exam) -> CopyCheck:
    """Queues a check of the exam, replacing the last one. The caller commits."""
    check = db.scalar(select(CopyCheck).where(CopyCheck.exam_id == exam.id))
    if check is None:
        check = CopyCheck(exam_id=exam.id)
        db.add(check)
    check.status = CopyCheckStatus.pending
    check.error = None
    check.queued_at = utcnow()
    check.finished_at = None
    db.flush()
    jobs.enqueue(db, JobKind.copy_check, check.id)
    return check


def ready(exam: Exam, now: datetime | None = None) -> bool:
    """Whether every student who will hand in has: the grace after the last deadline is over
    (a student who never started may still start and hand in until then) and nobody is still
    coding (the worker hands in the last ones a few seconds after that)."""
    if exam.started_at is None or exam.ends_at is None:
        return False
    deadlines = [
        exams.as_utc(session.deadline)
        for session in exam.sessions
        if session.state in exams.OPEN and session.deadline is not None
    ]
    last = max([exams.as_utc(exam.ends_at), *deadlines])
    return (now or utcnow()) > last + exams.GRACE and not any(
        session.state == SessionState.coding for session in exam.sessions
    )


def queue_finished(db: Session) -> int:
    """Queues a check for each exam that has just finished and has none yet. The worker's
    sweep runs this every few seconds; returns how many it queued."""
    unchecked = db.scalars(
        select(Exam).where(Exam.started_at.is_not(None), Exam.id.not_in(select(CopyCheck.exam_id)))
    ).all()
    queued = 0
    for exam in unchecked:
        if ready(exam):
            queue(db, exam)
            queued += 1
    db.commit()
    return queued


# Two answers to "print the sum of the even squares up to n", the second a renamed copy of
# the first, and a third written differently
SELF_CHECK = {
    "a": "n = int(input())\ntotal = 0\nfor i in range(1, n + 1):\n"
    "    if i % 2 == 0:\n        total += i * i\nprint(total)\n",
    "b": "count = int(input())\nanswer = 0\nfor k in range(1, count + 1):\n"
    "    if k % 2 == 0:\n        answer += k * k\nprint(answer)\n",
    "c": "n = int(input())\nprint(sum(x * x for x in range(2, n + 1, 2)))\n",
}


def main() -> int:
    found = jplag("python", SELF_CHECK)
    pairs = {(first, second): similarity for first, second, similarity, _, _ in found.pairs}
    print(f"JPlag found {len(pairs)} similar pair(s): {pairs}")
    copy = pairs.get(("a", "b"), pairs.get(("b", "a"), 0))
    if copy < 0.9 or any("c" in pair for pair in pairs):
        print("FAILED: expected only the renamed copy (a, b) to match")
        return 1
    print("ok")
    return 0


if __name__ == "__main__":
    sys.exit(main())
