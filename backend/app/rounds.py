"""A test round: the controlled evaluation's 15 exam sessions, run by a script through the API,
so it can be repeated as often as needed, on this laptop or against the deployed site.

    python -m app.rounds run      the 15 sessions, then their results as CSV files
    python -m app.rounds load     a running exam for the Locust load test (30 students)

It needs only the site's address and a teacher's login, from the environment:

    ROUND_URL        the site, like https://labexam.example.org (default http://localhost:8000)
    ROUND_TEACHER    a teacher's email (default teacher@example.com, the demo teacher)
    ROUND_PASSWORD   their password (default labexam-demo)
    ROUND_TAG        names this round (default RT and the date and time, like RT11221430)

`run` adds 15 students (roll numbers <tag>-01 to <tag>-15), four problems (C++, Java, Python,
SQL) with five versions each, and one exam per language with 4, 4, 4 and 3 seats. In every
exam the students are honest, planted (an AI-written answer) or copying their neighbour, as
app/round_answers.py says. Each one signs in, codes, hands in and takes the viva by typing
(one per exam also sends a recording); one per exam signs in again halfway, as after closing
the tab. Then the copy check runs, the detector scores the answers if it is installed, the
teacher (this script) signs off every session whose viva has nothing to review, and the
results are saved in ROUND_OUT/<tag>/ (default rounds/<tag>/): sessions.csv, pairs.csv and
summary.csv as `python -m app.trial export` writes them, scenarios.csv, and round.md, which
lists every check and the counts by scenario for the report.

A check that fails means something is broken (an answer not graded, a viva stuck, a copy not
paired); it prints FAIL and the round ends with exit code 1. What the detector, the viva and
the copy check caught is not a check: those are the round's findings, in summary.csv.

Nothing is deleted afterwards: a round's exams are its record. Each round uses new roll
numbers, so rounds never get in each other's way.
"""

import argparse
import json
import os
import sys
import time
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path

import httpx

from app import round_answers as answers
from app import trial

URL = os.environ.get("ROUND_URL", "http://localhost:8000").rstrip("/")
TEACHER = os.environ.get("ROUND_TEACHER", "teacher@example.com")
PASSWORD = os.environ.get("ROUND_PASSWORD", "labexam-demo")
OUT = Path(os.environ.get("ROUND_OUT", "rounds"))
LOGINS = Path(os.environ.get("ROUND_LOGINS", "loadtest/logins"))
LANGUAGES = ("cpp", "java", "python", "sql")
# The viva waits up to two minutes for the model's questions; scoring can take a while too
VIVA_TIMEOUT = 600
EMAIL_DOMAIN = "round.example.com"


class Stop(Exception):
    """The round can't go on."""


def now() -> str:
    return datetime.now(UTC).isoformat()


def ok(response: httpx.Response, expected: int = 200):
    if response.status_code != expected:
        request = response.request
        raise Stop(
            f"{request.method} {request.url.path} gave {response.status_code}: {response.text}"
        )
    return response.json() if response.content else None


def wait_for[T](what: str, check: Callable[[], T | None], timeout: float = 120) -> T:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if value := check():
            return value
        time.sleep(1)
    raise Stop(f"Timed out after {timeout:.0f} s waiting for {what}.")


def client(url: str = URL) -> httpx.Client:
    return httpx.Client(base_url=url, timeout=60, follow_redirects=True)


def sign_in(login: str, password: str, url: str = URL) -> httpx.Client:
    session = client(url)
    ok(session.post("/api/auth/login", json={"login": login, "password": password}))
    return session


@dataclass
class Seat:
    roll: str
    password: str
    language: str
    student: answers.Student
    exam_id: int = 0
    session_id: int = 0
    number: int = 0  # K or T in the student's version
    code: str = ""
    web: httpx.Client | None = None

    @property
    def path(self) -> str:
        return f"/api/student/exams/{self.exam_id}"


@dataclass
class Log:
    checks: list[tuple[bool, str]] = field(default_factory=list)

    def check(self, passed: bool, text: str) -> bool:
        self.checks.append((passed, text))
        print(f"  {'ok  ' if passed else 'FAIL'} {text}", flush=True)
        return passed

    def note(self, text: str) -> None:
        print(f"  ..   {text}", flush=True)

    @property
    def failed(self) -> int:
        return sum(not passed for passed, _ in self.checks)


def health(web: httpx.Client, log: Log) -> dict:
    status = ok(web.get("/api/health"))
    parts = ", ".join(
        f"{name} {status.get(name)}"
        for name in ("database", "sandbox", "ollama", "detector", "speech")
    )
    log.note(f"{URL}: {parts}")
    if status["database"] != "ok" or status["sandbox"] != "ok":
        raise Stop("The database or the code sandbox is down, so no exam can run.")
    return status


def add_students(teacher: httpx.Client, rolls: list[str], name: str) -> dict[str, str]:
    """New accounts, each with the password the Students page would print on a slip."""
    rows = ["name,roll no,email"] + [
        f"{name} {roll[-2:]},{roll},{roll.lower()}@{EMAIL_DOMAIN}" for roll in rolls
    ]
    made = ok(teacher.post("/api/students/import", json={"csv": "\n".join(rows) + "\n"}))
    if made["problems"]:
        raise Stop(f"Couldn't add the students: {made['problems']}")
    if made["already_there"]:
        raise Stop(f"{made['already_there'][0]} already exists: pick another ROUND_TAG.")
    return {login["roll_no"]: login["password"] for login in made["added"]}


def make_problem(teacher: httpx.Client, original: dict, versions: list[dict]) -> int:
    """Saves the problem and its versions (teacher-written, so approved at once) and waits
    until every version's solution has passed its own tests."""
    problem = ok(teacher.post("/api/problems", json=original), 201)
    for version in versions:
        ok(teacher.post(f"/api/problems/{problem['id']}/variants", json=version), 201)

    def checked():
        saved = ok(teacher.get(f"/api/problems/{problem['id']}"))
        states = [(v.get("check") or {}).get("status") for v in saved["variants"]]
        for version, state in zip(saved["variants"], states, strict=True):
            if state not in ("passed", "checking", None):
                raise Stop(
                    f"{original['title']}, version {version['number']}: its solution {state} "
                    "its own tests. Open the problem on the Problems page to see why."
                )
        return all(state == "passed" for state in states) and saved

    wait_for(f"the solution checks of {original['title']}", checked, timeout=300)
    return problem["id"]


def start_exam(
    teacher: httpx.Client, title: str, problem_id: int, language: str, seats: list[Seat]
):
    exam = ok(
        teacher.post(
            "/api/exams",
            json={
                "title": title,
                "questions": [{"problem_id": problem_id}],
                "duration_minutes": 30,
                "languages": [language],
                "rows": 1,
                "cols": len(seats),
            },
        ),
        201,
    )
    plan = [{"roll_no": seat.roll, "seat": f"A{n}"} for n, seat in enumerate(seats, start=1)]
    ok(teacher.put(f"/api/exams/{exam['id']}/seats", json={"students": plan}))
    started = ok(teacher.post(f"/api/exams/{exam['id']}/start"))
    sessions = {session["roll_no"]: session for session in started["sessions"]}
    for seat in seats:
        seat.exam_id = exam["id"]
        seat.session_id = sessions[seat.roll]["id"]
    versions = [sessions[seat.roll]["answers"][0]["variant_number"] for seat in seats]
    neighbours = all(a != b for a, b in zip(versions, versions[1:], strict=False))
    return exam["id"], versions, neighbours


def graded(result: dict | None) -> dict | None:
    return result if result and result["status"] not in ("queued", "grading", "checking") else None


def sit(seat: Seat, log: Log) -> None:
    """Codes and hands in, as the scenario says."""
    web = seat.web
    ok(web.post(f"{seat.path}/start"))
    view = ok(web.get(seat.path))
    seat.number = answers.number_in(view["answers"][0]["question"]["statement"])
    seat.code = answers.answer(seat.language, seat.student.style, seat.number)
    half = seat.code[: len(seat.code) // 2]
    ok(web.put(f"{seat.path}/code", json={"language": seat.language, "code": half}))
    events = []
    if seat.student.scenario == "planted":
        # The AI's answer comes in through the clipboard
        events.append({"kind": "paste", "at": now(), "chars": len(seat.code)})
    if seat.student.scenario == "copy":
        events += [{"kind": "focus_lost", "at": now()}] * 2
    if events:
        ok(web.post(f"{seat.path}/events", json={"events": events}), 204)

    if seat.student.speaks:
        # As after closing the tab: a fresh sign-in finds the same code and the same clock
        again = sign_in(seat.roll, seat.password)
        back = ok(again.get(seat.path))
        again.close()
        log.check(
            back["answers"][0]["code"] == half and back["deadline"] == view["deadline"],
            f"{seat.roll} signed in again mid-exam: code and deadline are back",
        )
        run = ok(
            web.post(f"{seat.path}/runs", json={"language": seat.language, "code": seat.code}), 202
        )
        result = wait_for(
            "a practice run", lambda: graded(ok(web.get(f"{seat.path}/runs/{run['id']}"))), 180
        )
        log.check(
            result["passed"] == result["total"] == 1,
            f"{seat.roll} practice run passed the sample test",
        )
    ok(web.post(f"{seat.path}/submit", json={"language": seat.language, "code": seat.code}))


def take_viva(seat: Seat, log: Log) -> None:
    web = seat.web
    view = wait_for(
        f"{seat.roll}'s viva questions",
        lambda: (v := ok(web.get(f"{seat.path}/viva")))["state"] == "answering" and v,
        timeout=VIVA_TIMEOUT,
    )
    questions = view["questions"]
    if seat.student.speaks:
        from app.exam_check import tone  # one second of tone: checks the upload, not hearing

        first = questions[0]
        ok(
            web.post(
                f"{seat.path}/viva/{first['id']}/audio",
                files={"audio": ("answer.wav", tone(), "audio/wav")},
            ),
            202,
        )
        heard = wait_for(
            f"{seat.roll}'s recording to be transcribed",
            lambda: (
                (q := ok(web.get(f"{seat.path}/viva"))["questions"][0])["transcript"] != "pending"
                and q
            ),
            timeout=300,
        )
        log.check(True, f"{seat.roll} sent a recording; transcript {heard['transcript']}")
    for question in questions:
        text = answers.viva_answer(
            seat.language, seat.student.scenario, question, seat.number, seat.code
        )
        ok(web.put(f"{seat.path}/viva/{question['id']}", json={"answer": text}))
    ok(web.post(f"{seat.path}/viva/finish"))


def run_round(tag: str, out: Path) -> int:
    log = Log()
    started = time.monotonic()
    print(f"Test round {tag} on {URL}", flush=True)
    teacher = sign_in(TEACHER, PASSWORD)
    status = health(teacher, log)

    seats = [
        Seat("", "", language, student)
        for language in LANGUAGES
        for student in answers.SEATING[language]
    ]
    rolls = [f"{tag}-{n:02d}" for n in range(1, len(seats) + 1)]
    passwords = add_students(teacher, rolls, f"Round {tag}")
    for seat, roll in zip(seats, rolls, strict=True):
        seat.roll, seat.password = roll, passwords[roll]
    log.check(True, f"added {len(rolls)} students, {rolls[0]} to {rolls[-1]}")

    exams: dict[str, int] = {}
    for language in LANGUAGES:
        original, versions = answers.problem(language, tag)
        problem_id = make_problem(teacher, original, versions)
        mine = [seat for seat in seats if seat.language == language]
        name = answers.LANGUAGE_NAMES[language]
        exam_id, numbers, apart = start_exam(
            teacher, f"Round {tag} · {name}", problem_id, language, mine
        )
        exams[language] = exam_id
        log.check(True, f"{name}: problem's 5 solutions pass; exam {exam_id} started")
        log.check(
            apart, f"{name}: neighbours got different versions ({', '.join(map(str, numbers))})"
        )

    for seat in seats:
        seat.web = sign_in(seat.roll, seat.password)
        sit(seat, log)
    log.check(True, "all 15 students coded and handed in")
    for exam_id in exams.values():
        ok(teacher.post(f"/api/exams/{exam_id}/end"))

    for seat in seats:
        result = wait_for(
            f"{seat.roll}'s answer to be graded",
            lambda seat=seat: graded(ok(seat.web.get(seat.path))["answers"][0]["result"]),
            timeout=300,
        )
        log.check(
            result["status"] == "graded" and result["passed"] == result["total"] > 0,
            f"{seat.roll} ({answers.LANGUAGE_NAMES[seat.language]}, {seat.student.scenario}): "
            f"{result['passed']}/{result['total']} hidden tests",
        )

    # All at once, as in a lab: each viva's clock starts when its questions are ready, so
    # answering one after another could let a later one run out of time
    with ThreadPoolExecutor(max_workers=len(seats)) as pool:
        for done in [pool.submit(take_viva, seat, log) for seat in seats]:
            done.result()
    log.check(True, "all 15 vivas answered and finished")

    for language, exam_id in exams.items():
        check = wait_for(
            f"the {language} copy check",
            lambda exam_id=exam_id: (
                (v := ok(teacher.get(f"/api/exams/{exam_id}/copy-check")))["status"]
                in ("done", "failed")
                and v
            ),
            timeout=300,
        )
        log.check(
            check["status"] == "done",
            f"{answers.LANGUAGE_NAMES[language]} copy check {check['status']}, "
            f"{len(check['pairs'])} pair(s) among {check['answers']} answers",
        )

    left_for_teacher = []
    for seat in seats:
        base = f"/api/exams/{seat.exam_id}/sessions/{seat.session_id}"
        review = wait_for(
            f"{seat.roll}'s viva to be scored",
            lambda base=base: (v := ok(teacher.get(f"{base}/viva")))["state"] == "scored" and v,
            timeout=VIVA_TIMEOUT,
        )
        if any(q["needs_review"] and q["score"] is None for q in review["questions"]):
            left_for_teacher.append(seat.roll)
        else:
            ok(teacher.post(f"{base}/finalise", json={"reason": f"Test round {tag}"}))
    log.check(True, f"every viva scored; {len(seats) - len(left_for_teacher)} signed off")
    if left_for_teacher:
        log.note(
            f"{len(left_for_teacher)} have answers the model couldn't score: score them on "
            f"Results, then sign off ({', '.join(left_for_teacher)})"
        )

    if status["detector"] == "ok":
        for exam_id in exams.values():
            wait_for(
                "the detector's scores",
                lambda exam_id=exam_id: all(
                    s["ai_score"] is not None
                    for s in ok(teacher.get(f"/api/exams/{exam_id}"))["sessions"]
                ),
                timeout=300,
            )
        log.check(True, "the detector scored every answer")
    else:
        log.note("the detector is off on this server (no model files), so no AI scores")

    sheet = [
        {"exam": seat.exam_id, "roll_no": seat.roll, "scenario": seat.student.scenario}
        for seat in seats
    ]
    results = ok(
        teacher.post("/api/trial/results", json={"exams": list(exams.values()), "scenarios": sheet})
    )
    folder = out / tag
    trial.write_all(
        folder,
        trial.Results(results["sessions"], results["pairs"], results["summary"]),
    )
    trial.write(folder / "scenarios.csv", sheet)

    rows = {row["roll_no"]: row for row in results["sessions"]}
    for index, seat in enumerate(seats):
        if seat.student.scenario != "copy":
            continue
        source = seats[index - 1].roll
        row = rows[seat.roll]
        log.check(
            row["copy_partner"] == source and row["copy_flagged"] is True,
            f"{seat.roll}'s copy matched {row['copy_partner'] or 'nobody'} "
            f"({row['copy_match'] or 0:.0%}), its source is {source}",
        )

    minutes = (time.monotonic() - started) / 60
    write_report(folder / "round.md", tag, status, log, results["summary"], minutes)
    print(f"\nResults in {folder}/ ({minutes:.0f} min)\n")
    trial.print_summary(results["summary"])
    if log.failed:
        print(f"\n{log.failed} check(s) FAILED: see above and {folder}/round.md")
        return 1
    print(f"\nAll {len(log.checks)} checks passed.")
    return 0


def write_report(path: Path, tag: str, status: dict, log: Log, summary: list[dict], minutes: float):
    lines = [
        f"# Test round {tag}",
        "",
        f"- Site: {URL}",
        f"- When: {datetime.now(UTC):%Y-%m-%d %H:%M} UTC, {minutes:.0f} minutes",
        "- Server: "
        + ", ".join(f"{k} {status.get(k)}" for k in ("sandbox", "ollama", "detector", "speech")),
        f"- Checks: {len(log.checks) - log.failed} of {len(log.checks)} passed",
        "",
        "## Found, by scenario",
        "",
        "| Scenario | Sessions | Low viva | AI flagged | Copy flagged | Any check |",
        "| --- | --- | --- | --- | --- | --- |",
        *(
            f"| {r['scenario']} | {r['sessions']} | {r['low_viva']} | {r['ai_flagged']} "
            f"| {r['copy_flagged']} | {r['any_check_flagged']} |"
            for r in summary
        ),
        "",
        "## Checks",
        "",
        *(f"- {'ok' if passed else '**FAIL**'}: {text}" for passed, text in log.checks),
        "",
    ]
    path.write_text("\n".join(lines), encoding="utf-8")


LOAD_SOLUTION = "a, b = map(int, input().split())\nprint(a + b)\n"


def load_problem(tag: str) -> tuple[dict, list[dict]]:
    def version(n: int) -> dict:
        pairs = [(n, 1), (n, 20), (-n, n), (10**9, n), (-7, -n)]
        return {
            "title": f"A + B (V{n})",
            "statement": "Read two integers on one line and print their sum.",
            "solution": LOAD_SOLUTION,
            "solution_language": "python",
            "tests": [
                {"input": f"{a} {b}\n", "expected_output": f"{a + b}\n", "sample": i == 0}
                for i, (a, b) in enumerate(pairs)
            ],
        }

    return version(0) | {"title": f"Load test {tag}: A + B"}, [version(n) for n in range(1, 5)]


def set_up_load(tag: str, students: int) -> int:
    """A started exam for loadtest/locustfile.py, with its logins in ROUND_LOGINS/<tag>.json."""
    print(f"Load test {tag} on {URL}", flush=True)
    teacher = sign_in(TEACHER, PASSWORD)
    health(teacher, Log())
    rolls = [f"LT{tag[2:]}-{n:02d}" for n in range(1, students + 1)]
    passwords = add_students(teacher, rolls, f"Load {tag}")
    original, versions = load_problem(tag)
    problem_id = make_problem(teacher, original, versions)
    # Six a row, like a lab bench, and wider when 26 rows (A to Z) aren't enough
    cols = max(6, -(-students // 26))
    title = f"Load test {tag}"
    exam = ok(
        teacher.post(
            "/api/exams",
            json={
                "title": title,
                "questions": [{"problem_id": problem_id}],
                "duration_minutes": 60,
                "languages": ["python", "cpp", "java"],
                "rows": -(-students // cols),
                "cols": cols,
                "viva_marks": 0,
            },
        ),
        201,
    )
    ok(
        teacher.put(
            f"/api/exams/{exam['id']}/seats",
            json={"students": [{"roll_no": roll} for roll in rolls]},
        )
    )
    ok(teacher.post(f"/api/exams/{exam['id']}/start"))
    LOGINS.mkdir(parents=True, exist_ok=True)
    setup = {
        "exam_title": title,
        "students": [{"login": roll, "password": passwords[roll]} for roll in rolls],
    }
    (LOGINS / f"{tag}.json").write_text(json.dumps(setup, indent=1), encoding="utf-8")
    print(f"  ok   exam {exam['id']} started with {students} students")
    print(f"  ok   logins in loadtest/logins/{tag}.json (throwaway accounts; not in git)")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="python -m app.rounds", description=__doc__.split("\n")[0]
    )
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("run", help="the 15 exam sessions and their results")
    load = commands.add_parser("load", help="a running exam for the Locust load test")
    load.add_argument("--students", type=int, default=30, choices=range(1, 301), metavar="N")
    args = parser.parse_args(argv)
    tag = os.environ.get("ROUND_TAG") or f"RT{datetime.now():%m%d%H%M}"
    try:
        if args.command == "load":
            return set_up_load(tag, args.students)
        return run_round(tag, OUT)
    except (Stop, httpx.HTTPError, ValueError) as error:
        print(f"  FAIL {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
