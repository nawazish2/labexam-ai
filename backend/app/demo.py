"""Gets the laptop ready for a demo: one finished DSA exam waiting for the teacher to mark, so
the results, the copy check, the hints and the sign-off can be shown without waiting.

    python -m app.demo prepare     about 2 minutes with Ollama; up to 5 without it
    python -m app.demo remove      the demo exam and its six students

It needs the DSA paper (`python -m app.practicals load --only dsa`), the worker and the sandbox.
Six made-up students (roll numbers 99902xx, password labexam-demo) sit "DSA Lab · Practical
exam (demo)" through the real API, as students would:

    A1 Aarav    honest: right answers to all three questions, explains them in the viva
    A2 Diya     honest
    A3 Kabir    right on Q1 and Q2, ran out of time on Q3
    A4 Meera    pastes in whole answers (the activity hint), explains them in the viva
    B2 Rohan    honest, leaves the window twice (the activity hint)
    B3 Sana     copies Aarav's code with the names changed, and can't explain it

Aarav and Sana sit two seats apart, so they get the same versions (the seat pattern only keeps
neighbours apart): the copy check pairs them, and the viva shows who wrote it. Nobody's mark
is signed off; that is left for the demo. The answers are the teacher's own solutions, so the
honest students' code is the reference code. Every mark comes from the same hidden tests and
viva as in a real exam.
"""

import argparse
import builtins
import io
import keyword
import os
import sys
import time
import tokenize
from collections.abc import Callable

import httpx
from sqlalchemy import delete, select

from app.db import SessionLocal
from app.models import Exam, Job, JobKind, Role, Submission, User
from app.sandbox import SandboxClient, SandboxError
from app.security import hash_password
from app.viva import WAIT as VIVA_WAIT

API_URL = os.environ.get("API_URL", "http://localhost:8000")
TEACHER = os.environ.get("DEMO_TEACHER", "teacher@example.com")
PASSWORD = os.environ.get("DEMO_PASSWORD", "labexam-demo")
TITLE = "DSA Lab · Practical exam (demo)"
PAPER = ["DSA: Sorting", "DSA: Linked list", "DSA: Graph traversal"]
DOMAIN = "@demo.example.com"

# (roll, name, seat, part played)
STUDENTS = [
    ("9990201", "Aarav Mehta", "A1", "honest"),
    ("9990202", "Diya Sharma", "A2", "honest"),
    ("9990203", "Kabir Singh", "A3", "ran out of time"),
    ("9990204", "Meera Iyer", "A4", "pasted"),
    ("9990205", "Rohan Das", "B2", "left the window"),
    ("9990206", "Sana Khan", "B3", "copied A1"),
]
SOURCE, COPIER = "9990201", "9990206"
EXPLAIN = (
    "My program first reads the whole input into a list, then the main loop goes through it "
    "once and keeps the result so far, and at the end it prints the result in the format the "
    "question asks for. For the edge case of an empty or one-item input it prints it as it is."
)
MODIFY = (
    "I would change the condition in the main loop and keep the rest the same, then check it "
    "on the sample input again by hand before running it."
)
DONT_KNOW = "I'm not sure. I think it just works."


class DemoFailed(Exception):
    pass


def ok(response: httpx.Response, expected: int = 200) -> dict:
    if response.status_code != expected:
        request = response.request
        raise DemoFailed(
            f"{request.method} {request.url.path} gave {response.status_code}: {response.text}"
        )
    return response.json() if response.content else {}


def wait_for[T](what: str, check: Callable[[], T | None], timeout: float = 120) -> T:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if value := check():
            return value
        time.sleep(1)
    raise DemoFailed(f"Timed out waiting for {what}. Are the worker and the sandbox running?")


def sign_in(login: str) -> httpx.Client:
    client = httpx.Client(base_url=API_URL, timeout=30)
    ok(client.post("/api/auth/login", json={"login": login, "password": PASSWORD}))
    return client


# Short names a copier swaps for others; longer ones get "my_" in front
SWAPS = {"i": "k", "j": "m", "a": "arr", "n": "size", "x": "val", "y": "other", "s": "text"}


def renamed(code: str) -> str:
    """The same Python program with its variables and functions renamed, the way a copier
    hides a copy. Attributes and keyword arguments keep their names, so it still runs."""
    tokens = list(tokenize.generate_tokens(io.StringIO(code).readline))
    defined: set[str] = set()
    skip: set[tuple[int, int]] = set()  # attributes and keyword arguments: never renamed
    keywords: set[str] = set()
    depth = 0
    signature: int | None = None  # the depth of the def parameter list we are in, if any
    for i, token in enumerate(tokens[:-1]):
        before = tokens[i - 1].string if i else ""
        after = tokens[i + 1].string
        if token.type == tokenize.OP and token.string in "([{":
            depth += 1
            if i >= 2 and tokens[i - 2].string == "def":
                signature = depth
        elif token.type == tokenize.OP and token.string in ")]}":
            if depth == signature:
                signature = None
            depth -= 1
        if token.type != tokenize.NAME:
            continue
        parameter = signature == depth and before in ("(", ",")
        if before == ".":
            skip.add(token.start)
        elif depth > 0 and not parameter and after == "=" and before in "(,":
            # A keyword argument: its parameter must keep its name too
            skip.add(token.start)
            keywords.add(token.string)
        elif before == "def":
            # Only top-level functions: methods are called by attribute, which keeps its name
            if tokens[i - 1].start[1] == 0:
                defined.add(token.string)
        elif (depth == 0 and after in ("=", ",")) or before in ("for", "lambda") or parameter:
            defined.add(token.string)
    keep = set(keyword.kwlist) | set(dir(builtins)) | {"_", "self"}
    names = {name: SWAPS.get(name, f"my_{name}") for name in defined - keep - keywords}
    lines = code.splitlines(keepends=True)
    # Right to left, so the columns still to change stay where they were
    for token in reversed(tokens):
        if token.type == tokenize.NAME and token.string in names and token.start not in skip:
            row, col = token.start
            line = lines[row - 1]
            lines[row - 1] = line[:col] + names[token.string] + line[col + len(token.string) :]
    return "# my solution\n" + "".join(lines)


def predicted(sandbox: SandboxClient, code: str, stdin: str) -> str:
    """What the student's own code prints for the viva's unseen input: an honest student who
    understands their code says this."""
    try:
        return sandbox.run("python", code, stdin, time_limit_ms=5000).stdout.strip() or "Nothing"
    except SandboxError:
        return "I'm not sure."


def make_students() -> None:
    with SessionLocal() as db:
        found = {
            user.roll_no: user
            for user in db.scalars(select(User).where(User.email.endswith(DOMAIN)))
        }
        for roll, name, _, _ in STUDENTS:
            user = found.get(roll)
            if user is None:
                db.add(
                    User(
                        name=name,
                        email=f"{roll}{DOMAIN}",
                        roll_no=roll,
                        role=Role.student,
                        password_hash=hash_password(PASSWORD),
                    )
                )
            else:
                user.password_hash = hash_password(PASSWORD)
        db.commit()


def remove() -> int:
    with SessionLocal() as db:
        users = select(User.id).where(User.email.endswith(DOMAIN))
        submissions = select(Submission.id).where(Submission.user_id.in_(users))
        db.execute(
            delete(Job).where(
                Job.kind.in_([JobKind.grade, JobKind.detect]), Job.subject_id.in_(submissions)
            )
        )
        exams = list(db.scalars(select(Exam).where(Exam.title == TITLE)))
        for exam in exams:
            db.delete(exam)
        db.flush()
        db.execute(delete(User).where(User.email.endswith(DOMAIN)))
        db.commit()
        return len(exams)


def prepare() -> None:
    teacher = sign_in(TEACHER)
    problems = {p["title"]: p for p in ok(teacher.get("/api/problems"))}
    missing = [title for title in PAPER if title not in problems]
    if missing:
        raise DemoFailed(
            f"{', '.join(missing)} isn't loaded. Run `python -m app.practicals load --only dsa`."
        )
    if remove():
        print("Removed the earlier demo exam.")
    make_students()

    exam = ok(
        teacher.post(
            "/api/exams",
            json={
                "title": TITLE,
                "questions": [{"problem_id": problems[title]["id"]} for title in PAPER],
                "duration_minutes": 30,
                "languages": ["python"],
                "rows": 2,
                "cols": 4,
            },
        ),
        201,
    )
    path = f"/api/exams/{exam['id']}"
    seats = [{"roll_no": roll, "seat": seat} for roll, _, seat, _ in STUDENTS]
    ok(teacher.put(f"{path}/seats", json={"students": seats}))
    ok(teacher.post(f"{path}/start"))
    print(f"Exam {exam['id']} started with {len(STUDENTS)} students.")

    # Each student's own versions, by the answer keys the server gave out
    with SessionLocal() as db:
        sessions = db.get(Exam, exam["id"]).sessions
        solutions = {
            s.student.roll_no: [
                a.variant.solution for a in sorted(s.answers, key=lambda a: a.question.position)
            ]
            for s in sessions
        }

    students = {roll: sign_in(roll) for roll, _, _, _ in STUDENTS}
    mine = f"/api/student/exams/{exam['id']}"
    written: dict[str, list[str]] = {}
    for roll, name, seat, part in STUDENTS:
        student = students[roll]
        ok(student.post(f"{mine}/start"))
        code = list(solutions[roll])
        if roll == COPIER:
            code = [renamed(answer) for answer in written[SOURCE]]
        if part == "ran out of time":
            code[2] = "# ran out of time\n"
        events = []
        if part == "pasted":
            events = [{"kind": "paste", "at": now(), "chars": len(answer)} for answer in code]
        if part == "left the window":
            events = [{"kind": "focus_lost", "at": now()} for _ in range(2)]
        for position, answer in enumerate(code[:-1]):
            ok(student.put(f"{mine}/code", json=code_in(position, answer)))
        if events:
            ok(student.post(f"{mine}/events", json={"events": events}), 204)
        ok(student.post(f"{mine}/submit", json=code_in(len(code) - 1, code[-1])))
        written[roll] = code
        print(f"  {seat} {name}: handed in ({part})")

    sandbox = SandboxClient()
    waiting = VIVA_WAIT.total_seconds() + 120
    for roll, name, seat, _ in STUDENTS:
        student = students[roll]
        questions = wait_for(
            f"{name}'s viva questions",
            lambda s=student: (
                (v := ok(s.get(f"{mine}/viva")))["state"] == "answering" and v["questions"]
            ),
            timeout=waiting,
        )
        for question in questions:
            if roll == COPIER:
                answer = DONT_KNOW
            elif question["kind"] == "predict" and question["input"] is not None:
                about = question.get("about") or 0
                answer = predicted(sandbox, written[roll][about], question["input"])
            else:
                answer = MODIFY if question["kind"] == "modify" else EXPLAIN
            ok(student.put(f"{mine}/viva/{question['id']}", json={"answer": answer}))
        ok(student.post(f"{mine}/viva/finish"))
        print(f"  {seat} {name}: viva answered")

    ok(teacher.post(f"{path}/end"))
    check = wait_for(
        "the copy check",
        lambda: (c := ok(teacher.get(f"{path}/copy-check")))["status"] in ("done", "failed") and c,
        timeout=300,
    )
    if check["status"] == "failed":
        print(f"The copy check failed: {check['error']}")
    else:
        top = max(check["pairs"], key=lambda pair: pair["similarity"], default=None)
        if top:
            print(
                f"Copy check: {len(check['pairs'])} pairs; closest {top['first']['name']} and "
                f"{top['second']['name']}, {round(100 * top['similarity'])}% alike on "
                f"Q{top['position'] + 1}."
            )
    print(
        f"\nReady. Open {TITLE} from Exams as {TEACHER}: Results to mark and sign off, Copy "
        "check for the pair. The students sign in with their roll numbers and labexam-demo."
    )


def code_in(position: int, code: str) -> dict:
    return {"question": position, "language": "python", "code": code}


def now() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m app.demo", description=__doc__.split("\n")[0])
    parser.add_argument("command", choices=["prepare", "remove"])
    args = parser.parse_args(argv)
    if args.command == "remove":
        print(f"Removed {remove()} demo exam(s) and the demo students.")
        return 0
    try:
        prepare()
    except (DemoFailed, httpx.HTTPError) as error:
        print(f"FAILED: {error}")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
