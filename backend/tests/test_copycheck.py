import json
import re
import shutil
import zipfile
from datetime import timedelta
from pathlib import Path

import pytest
from sqlalchemy import select
from sqlalchemy.orm import sessionmaker

from app import copycheck, worker
from app.config import get_settings
from app.exams import as_utc
from app.models import (
    CopyCheck,
    CopyCheckStatus,
    Exam,
    Job,
    JobKind,
    JobStatus,
    SessionState,
    utcnow,
)
from tests.fakes import FakeSandbox

SUM = "a, b = map(int, input().split())\nprint(a + b)\n"
COPY = "x, y = map(int, input().split())\nprint(x + y)\n"
OTHER = "import sys\nprint(sum(int(t) for t in sys.stdin.read().split()))\n"
CPP = "#include <iostream>\nint main() { int a, b; std::cin >> a >> b; std::cout << a + b; }\n"


def hand_in(sign_in, exam: dict, student, language: str, code: str) -> None:
    path = f"/api/student/exams/{exam['id']}"
    client = sign_in(student)
    assert client.post(f"{path}/start").status_code == 200
    reply = client.post(f"{path}/submit", json={"language": language, "code": code})
    assert reply.status_code == 200, reply.text


@pytest.fixture
def finished(as_teacher, sign_in, sqlite_db, live, students) -> Exam:
    """Three students handed in Python (two of them the same program renamed), one handed in
    C++, and the teacher ended the exam."""
    for student, language, code in zip(
        students,
        ["python", "python", "python", "cpp"],
        [SUM, COPY, OTHER, CPP],
        strict=True,
    ):
        hand_in(sign_in, live, student, language, code)
    assert as_teacher.post(f"/api/exams/{live['id']}/end").status_code == 200
    sqlite_db.expire_all()
    exam = sqlite_db.get(Exam, live["id"])
    past_the_grace(sqlite_db, exam)
    return exam


def past_the_grace(db, exam: Exam) -> None:
    """Moves the exam's end, and every deadline, back past the grace after it."""
    earlier = timedelta(minutes=1)
    exam.ends_at = as_utc(exam.ends_at) - earlier
    for session in exam.sessions:
        if session.deadline is not None:
            session.deadline = as_utc(session.deadline) - earlier
    db.commit()


def session_ids(exam: Exam) -> list[str]:
    """Each student's session id as JPlag's answer name, in roll-number order."""
    by_roll = sorted(exam.sessions, key=lambda session: session.student.roll_no)
    return [str(session.id) for session in by_roll]


class FakeJplag:
    """Finds the first two answers it is given alike, and records each call."""

    def __init__(self, skipped: dict[str, str] | None = None) -> None:
        self.calls: list[tuple[str, dict[str, str]]] = []
        self.skipped = skipped or {}

    def __call__(self, language: str, sources: dict[str, str]) -> copycheck.Found:
        self.calls.append((language, sources))
        first, second = sorted(sources, key=int)[:2]
        return copycheck.Found(
            pairs=[(second, first, 0.93, 0.95, [[1, 2, 1, 2]])],
            skipped={name: why for name, why in self.skipped.items() if name in sources},
        )


def test_nothing_is_checked_while_students_can_still_hand_in(sqlite_db, live, sign_in, students):
    hand_in(sign_in, live, students[0], "python", SUM)

    assert copycheck.queue_finished(sqlite_db) == 0
    assert sqlite_db.scalars(select(CopyCheck)).all() == []


def test_a_finished_exam_is_checked_once(sqlite_db, finished):
    assert copycheck.queue_finished(sqlite_db) == 1
    assert copycheck.queue_finished(sqlite_db) == 0

    [check] = sqlite_db.scalars(select(CopyCheck)).all()
    assert (check.exam_id, check.status) == (finished.id, CopyCheckStatus.pending)
    [job] = sqlite_db.scalars(select(Job).where(Job.kind == JobKind.copy_check)).all()
    assert job.subject_id == check.id


def test_an_exam_waits_out_the_grace_and_students_still_coding(
    as_teacher, sqlite_db, sign_in, live, students
):
    path = f"/api/student/exams/{live['id']}"
    sign_in(students[0]).post(f"{path}/start")
    as_teacher.post(f"/api/exams/{live['id']}/end")
    sqlite_db.expire_all()
    exam = sqlite_db.get(Exam, live["id"])

    # Within the grace, students who never started may still start and hand in
    assert copycheck.queue_finished(sqlite_db) == 0
    past_the_grace(sqlite_db, exam)
    # The worker hands in the coder's last autosave a few seconds after the grace
    assert copycheck.queue_finished(sqlite_db) == 0
    session = next(s for s in exam.sessions if s.student_id == students[0].id)
    session.state = SessionState.submitted
    sqlite_db.commit()
    assert copycheck.queue_finished(sqlite_db) == 1


def test_answers_are_compared_language_by_language(sqlite_db, finished, monkeypatch):
    fake = FakeJplag(skipped={session_ids(finished)[2]: "Too short to compare"})
    monkeypatch.setattr(copycheck, "jplag", fake)
    check = copycheck.queue(sqlite_db, finished)
    sqlite_db.commit()

    copycheck.run(sqlite_db, check.id)

    ids = session_ids(finished)
    # The one C++ answer has nothing to be compared with
    assert [(language, sorted(sources)) for language, sources in fake.calls] == [
        ("python", sorted(ids[:3]))
    ]
    assert fake.calls[0][1][ids[1]] == COPY
    assert (check.status, check.answers, check.error) == (CopyCheckStatus.done, 4, None)
    assert check.skipped == [{"session_id": int(ids[2]), "reason": "Too short to compare"}]
    [pair] = check.pairs
    assert {str(pair.first_id), str(pair.second_id)} == {ids[0], ids[1]}
    assert (pair.similarity, pair.matches) == (0.93, [[1, 2, 1, 2]])


def test_the_teacher_sees_both_answers_of_each_pair(as_teacher, sqlite_db, finished, monkeypatch):
    path = f"/api/exams/{finished.id}/copy-check"
    assert as_teacher.get(path).json()["status"] == "waiting"
    monkeypatch.setattr(copycheck, "jplag", FakeJplag())
    copycheck.queue_finished(sqlite_db)
    assert as_teacher.get(path).json()["status"] == "pending"

    copycheck.run(sqlite_db, sqlite_db.scalar(select(CopyCheck.id)))
    view = as_teacher.get(path).json()

    assert (view["status"], view["answers"], view["skipped"]) == ("done", 4, [])
    [pair] = view["pairs"]
    sides = {pair["first"]["name"]: pair["first"], pair["second"]["name"]: pair["second"]}
    assert sorted(sides) == ["Student 1", "Student 2"]
    assert sides["Student 2"]["code"] == COPY
    assert sides["Student 1"]["language"] == "python"
    assert {sides["Student 1"]["seat"], sides["Student 2"]["seat"]} == {"A1", "A2"}
    # Seats next to each other get different versions
    assert (pair["neighbours"], pair["same_variant"]) == (True, False)
    assert pair["similarity"] == 0.93


def test_running_the_check_again(as_teacher, sqlite_db, finished, monkeypatch):
    path = f"/api/exams/{finished.id}/copy-check"
    monkeypatch.setattr(copycheck, "jplag", FakeJplag())
    copycheck.queue_finished(sqlite_db)

    assert as_teacher.post(path).status_code == 409  # still queued
    copycheck.run(sqlite_db, sqlite_db.scalar(select(CopyCheck.id)))
    again = as_teacher.post(path)

    assert again.status_code == 200
    assert (again.json()["status"], again.json()["pairs"]) == ("pending", [])
    assert len(sqlite_db.scalars(select(CopyCheck)).all()) == 1
    jobs = sqlite_db.scalars(select(Job).where(Job.kind == JobKind.copy_check)).all()
    assert len(jobs) == 2


def test_the_check_cant_run_before_the_exam_ends(as_teacher, live):
    reply = as_teacher.post(f"/api/exams/{live['id']}/copy-check")

    assert reply.status_code == 409
    assert "ended" in reply.json()["detail"]


def test_a_failed_check_shows_why(as_teacher, engine, sqlite_db, finished, monkeypatch):
    def broken(language, sources):
        raise copycheck.jobs.JobFailed("Java isn't installed, so JPlag can't run.")

    monkeypatch.setattr(copycheck, "jplag", broken)
    copycheck.queue_finished(sqlite_db)
    sessions = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)

    copy_lane = worker.lane(worker.tasks(FakeSandbox()), worker.LANES["copy"][0])
    assert worker.run_next(sessions, copy_lane)

    view = as_teacher.get(f"/api/exams/{finished.id}/copy-check").json()
    assert view["status"] == "failed"
    assert view["error"] == "Java isn't installed, so JPlag can't run."
    job = sqlite_db.scalar(select(Job).where(Job.kind == JobKind.copy_check))
    sqlite_db.refresh(job)
    assert job.status == JobStatus.failed


def write_result(path: Path, files: dict[str, object]) -> Path:
    with zipfile.ZipFile(path, "w") as result:
        for name, content in files.items():
            result.writestr(name, json.dumps(content))
    return path


def match(first: tuple[int, int], second: tuple[int, int]) -> dict:
    return {
        "startInFirst": {"line": first[0]},
        "endInFirst": {"line": first[1]},
        "startInSecond": {"line": second[0]},
        "endInSecond": {"line": second[1]},
    }


def test_reading_jplags_result_file(tmp_path):
    similarities = {"AVG": 0.8, "MAX": 0.9, "LONGEST_MATCH": 20}
    result = write_result(
        tmp_path / "result.jplag",
        {
            "runInformation.json": {
                "failedSubmissions": [
                    {"submissionId": "7", "submissionState": "TOO_SMALL"},
                    {"submissionId": "8", "submissionState": "CANNOT_PARSE"},
                ]
            },
            "topComparisons.json": [
                {"firstSubmission": "1", "secondSubmission": "2", "similarities": similarities},
                {
                    "firstSubmission": "3",
                    "secondSubmission": "1",
                    "similarities": {"AVG": 0.1, "MAX": 0.2},
                },
            ],
            # JPlag may name the file the other way round; the lines follow its own order
            "comparisons/2-1.json": {
                "firstSubmissionId": "2",
                "matches": [match((5, 9), (4, 8)), match((1, 2), (1, 3))],
            },
        },
    )

    found = copycheck.read_result(result)

    assert found.skipped == {"7": "Too short to compare", "8": "Couldn't be read as code"}
    # The pair below 30 % is dropped; lines are put in the pair's order
    assert found.pairs == [("1", "2", 0.8, 0.9, [[1, 3, 1, 2], [4, 8, 5, 9]])]


def test_reading_which_answers_jplag_couldnt_use_from_its_log():
    log = (
        "[ERROR] AntlrLoggerErrorListener - ANTLR error - in /tmp/x/answers/12/main.py line 1:6\n"
        "[ERROR] Submission - Submission 13 contains 2 tokens, which is below the minimum\n"
        "[ERROR] CLI - Not enough valid submissions! (found 1 valid submissions)\n"
    )

    assert copycheck.skipped_from_log(log, {"12", "13", "14"}) == {
        "12": "Couldn't be read as code",
        "13": "Too short to compare",
    }


def test_answers_jplag_couldnt_read_at_all_are_all_listed():
    log = "[ERROR] CLI - Not enough valid submissions! (found 0 valid submissions)\n"

    assert copycheck.skipped_from_log(log, {"1", "2"}) == {
        "1": "Couldn't be read as code",
        "2": "Couldn't be read as code",
    }


def test_a_missing_jplag_is_a_clear_failure(monkeypatch, tmp_path):
    monkeypatch.setattr(get_settings(), "jplag_jar", str(tmp_path / "missing.jar"))

    with pytest.raises(copycheck.jobs.JobFailed, match="JPlag isn't installed"):
        copycheck.jplag("python", {"1": SUM, "2": COPY})


real_jplag = pytest.mark.skipif(
    not (Path(get_settings().jplag_jar).is_file() and shutil.which("java")),
    reason="JPlag and Java are only in the backend image",
)


@real_jplag
def test_jplag_catches_a_renamed_copy():
    found = copycheck.jplag("python", copycheck.SELF_CHECK)

    [(first, second, similarity, _, matches)] = found.pairs
    assert {first, second} == {"a", "b"}
    assert similarity > 0.9
    assert matches == [[1, 6, 1, 6]]


@real_jplag
def test_jplag_with_too_few_readable_answers():
    found = copycheck.jplag("python", {"1": SUM, "2": "def f(:\n"})

    assert found.pairs == []
    assert found.skipped == {"2": "Too short to compare"}


# Each a short lab answer and a copy with every name changed
SECOND_SMALLEST = """#include <bits/stdc++.h>
using namespace std;
int main() {
    int n; cin >> n;
    set<long long> s;
    for (int i = 0; i < n; i++) {
        long long x; cin >> x; s.insert(x);
    }
    if (s.size() < 2) { cout << -1; return 0; }
    cout << *next(s.begin());
}
"""
EVEN_SUM = """#include <stdio.h>
int main(void) {
    int count, total = 0;
    scanf("%d", &count);
    for (int i = 1; i <= count; i++) {
        if (i % 2 == 0) total += i * i;
    }
    printf("%d\\n", total);
    return 0;
}
"""
MAX_OF = """import java.util.*;
public class Main {
    public static void main(String[] args) {
        Scanner in = new Scanner(System.in);
        int n = in.nextInt(), best = Integer.MIN_VALUE;
        for (int i = 0; i < n; i++) {
            best = Math.max(best, in.nextInt());
        }
        System.out.println(best);
    }
}
"""


def renamed(code: str, names: dict[str, str]) -> str:
    for old, new in names.items():
        code = re.sub(rf"\b{old}\b", new, code)
    return code


@real_jplag
@pytest.mark.parametrize(
    ("language", "first", "second"),
    [
        ("cpp", SECOND_SMALLEST, renamed(SECOND_SMALLEST, {"n": "count", "s": "seen", "x": "v"})),
        ("c", EVEN_SUM, renamed(EVEN_SUM, {"count": "limit", "total": "sum", "i": "k"})),
        ("java", MAX_OF, renamed(MAX_OF, {"in": "sc", "best": "top", "i": "j"})),
        (
            "sql",
            "SELECT name, salary FROM emp WHERE dept = 'IT' ORDER BY salary DESC;",
            "select name, salary from emp where dept = 'IT' order by salary desc;",
        ),
    ],
)
def test_jplag_reads_every_lab_language(language, first, second):
    found = copycheck.jplag(language, {"1": first, "2": second})

    assert found.skipped == {}
    [(_, _, similarity, _, _)] = found.pairs
    assert similarity > 0.9


def test_answers_the_check_didnt_compare_have_no_match(
    as_teacher, sqlite_db, finished, monkeypatch
):
    third = next(s for s in finished.sessions if s.submission.source == OTHER)
    fake = FakeJplag(skipped={str(third.id): copycheck.SKIP_REASONS["TOO_SMALL"]})
    monkeypatch.setattr(copycheck, "jplag", fake)
    copycheck.queue_finished(sqlite_db)
    copycheck.run(sqlite_db, sqlite_db.scalar(select(CopyCheck.id)))

    seats = as_teacher.get(f"/api/exams/{finished.id}").json()["sessions"]
    matches = {seat["name"]: seat["copy_match"] for seat in seats}

    # The pair, then one JPlag skipped, then the only C++ answer
    assert matches["Student 1"] == matches["Student 2"] == 0.93
    assert matches["Student 3"] is None
    assert matches["Student 4"] is None


@pytest.mark.parametrize("active", [None, CopyCheckStatus.pending, CopyCheckStatus.running])
def test_extended_student_refreshes_copy_results(
    as_teacher, sqlite_db, live, students, sign_in, monkeypatch, active
):
    # Two answers are compared before an absent student receives extra time.
    for student in students[:2]:
        hand_in(sign_in, live, student, "python", SUM)
    exam = sqlite_db.get(Exam, live["id"])
    earlier = utcnow() - timedelta(minutes=1)
    exam.ends_at = earlier
    for session in exam.sessions:
        session.deadline = earlier
    sqlite_db.commit()
    monkeypatch.setattr(copycheck, "jplag", FakeJplag())
    assert copycheck.queue_finished(sqlite_db) == 1
    check = sqlite_db.scalar(select(CopyCheck))
    copycheck.run(sqlite_db, check.id)
    assert as_teacher.get(f"/api/exams/{exam.id}/copy-check").json()["pairs"]
    if active:
        check.status = active
        sqlite_db.commit()

    late = next(s for s in exam.sessions if s.student_id == students[2].id)
    assert (
        as_teacher.post(
            f"/api/exams/{exam.id}/sessions/{late.id}/extend", json={"minutes": 5}
        ).status_code
        == 200
    )
    view = as_teacher.get(f"/api/exams/{exam.id}/copy-check").json()
    assert view["status"] == "waiting" and view["pairs"] == []
    assert all(
        s["copy_match"] is None for s in as_teacher.get(f"/api/exams/{exam.id}").json()["sessions"]
    )
    assert copycheck.queue_finished(sqlite_db) == 0

    hand_in(sign_in, live, students[2], "python", COPY)
    sqlite_db.expire_all()
    # Once this late answer arrives, even a completed result from the old job is stale.
    if active:
        assert copycheck.queue_finished(sqlite_db) == 0
        check.status = CopyCheckStatus.done
        check.finished_at = utcnow()
        sqlite_db.commit()
    assert as_teacher.get(f"/api/exams/{exam.id}/copy-check").json()["status"] == "waiting"
    assert copycheck.queue_finished(sqlite_db) == 1
    assert copycheck.queue_finished(sqlite_db) == 0
    copycheck.run(sqlite_db, check.id)
    view = as_teacher.get(f"/api/exams/{exam.id}/copy-check").json()
    assert view["status"] == "done" and view["answers"] == 3
    assert copycheck.queue_finished(sqlite_db) == 0
