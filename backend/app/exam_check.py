"""End-to-end check of a whole exam through the real API, the worker and the sandbox:

    python -m app.exam_check

A teacher sets up A + B, seats two students and starts the exam. The first student's clock
socket must show them starting without being asked. The first student runs the sample test
and hands in a right answer. The second only autosaves a wrong one before the
teacher ends the exam, so the server must hand it in by itself. Both must come back graded.
Then the first student takes the viva on their code, speaking one answer (Whisper) and
typing the rest; the questions come from Ollama (CI uses tests/fake_ollama.py) or, without
it, from the fallbacks. The second student never takes theirs, so the teacher ends it. The two
answers differ in one character, so the copy check (JPlag) that runs once the exam is over must
pair them. The teacher signs off both students' marks. With API_URL=https://nginx (as on the
lab's Wi-Fi) and API_CA_FILE set to nginx's certificate authority, it all goes over https and
wss, checked against that authority. It takes a minute or two, mostly
waiting out the grace after the deadline, and deletes everything it made at the end.
"""

import io
import json
import math
import os
import ssl
import struct
import sys
import time
import uuid
import wave
from collections.abc import Callable

import httpx
from sqlalchemy import delete, select
from sqlalchemy.orm import Session
from websockets.sync.client import ClientConnection, connect

from app.db import SessionLocal
from app.exams import GRACE
from app.models import (
    CopyCheck,
    Exam,
    ExamSession,
    Job,
    JobKind,
    Problem,
    Role,
    Submission,
    User,
    utcnow,
)
from app.security import hash_password
from app.viva import WAIT as VIVA_WAIT
from app.worker import SWEEP_SECONDS

API_URL = os.environ.get("API_URL", "http://localhost:8000")
# nginx's own certificate authority (labexam-ca.crt), for an https API_URL
TLS = ssl.create_default_context(cafile=os.environ.get("API_CA_FILE") or None)
RIGHT = "a, b = map(int, input().split())\nprint(a + b)\n"
WRONG = "a, b = map(int, input().split())\nprint(a - b)\n"
PROBLEM = {
    "title": "A + B (exam check)",
    "statement": "Read two integers and print their sum.",
    "solution": RIGHT,
    "solution_language": "python",
    "tests": [
        {"input": "2 3\n", "expected_output": "5\n", "sample": True},
        {"input": "10 20\n", "expected_output": "30\n"},
        {"input": "-4 4\n", "expected_output": "0\n"},
    ],
}


class CheckFailed(Exception):
    pass


def ok(response: httpx.Response, expected: int = 200):
    if response.status_code != expected:
        request = response.request
        raise CheckFailed(
            f"{request.method} {request.url.path} gave {response.status_code}: {response.text}"
        )
    return response.json() if response.content else None


def wait_for[T](what: str, check: Callable[[], T | None], timeout: float = 60) -> T:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if value := check():
            return value
        time.sleep(0.5)
    raise CheckFailed(f"Timed out waiting for {what}. Is the worker running?")


def sign_in(login: str, password: str) -> httpx.Client:
    client = httpx.Client(base_url=API_URL, timeout=15, verify=TLS)
    ok(client.post("/api/auth/login", json={"login": login, "password": password}))
    return client


def clock(student: httpx.Client, path: str) -> ClientConnection:
    """The exam page's live socket, signed in with the student's login cookie."""
    url = API_URL.replace("http", "ws", 1) + path
    cookie = "; ".join(f"{name}={value}" for name, value in student.cookies.items())
    tls = TLS if url.startswith("wss://") else None
    return connect(url, additional_headers={"Cookie": cookie}, open_timeout=10, ssl=tls)


def read_clock(socket: ClientConnection) -> dict:
    message = json.loads(socket.recv(timeout=10))
    if message["type"] != "clock":
        raise CheckFailed(f"The clock socket sent {message}")
    return message["data"]


def step(text: str) -> None:
    print(f"  ok: {text}")


def graded(result: dict | None) -> dict | None:
    return result if result and result["status"] not in ("queued", "grading", "checking") else None


def run(teacher: httpx.Client, first: httpx.Client, second: httpx.Client, rolls: list[str]):
    problem = ok(teacher.post("/api/problems", json=PROBLEM), 201)
    problem_path = f"/api/problems/{problem['id']}"
    check = wait_for(
        "the problem's solution check",
        lambda: graded(ok(teacher.get(problem_path))["variants"][0]["check"]),
    )
    if check["status"] != "passed":
        raise CheckFailed(f"The problem's own solution failed its tests: {check}")
    step("problem saved and its solution passed its own tests")

    exam = ok(
        teacher.post(
            "/api/exams",
            json={
                "title": "Exam check",
                "questions": [{"problem_id": problem["id"]}],
                "duration_minutes": 30,
                "languages": ["python", "cpp"],
                "rows": 1,
                "cols": 2,
            },
        ),
        201,
    )
    exam_path = f"/api/exams/{exam['id']}"
    plan = {"students": [{"roll_no": roll} for roll in rolls]}
    seats = [
        session["seat"] for session in ok(teacher.put(f"{exam_path}/seats", json=plan))["sessions"]
    ]
    ok(teacher.post(f"{exam_path}/start"))
    step(f"exam started with students in seats {', '.join(seats)}")

    path = f"/api/student/exams/{exam['id']}"
    view = ok(first.get(path))
    question = view["answers"][0]["question"]
    if not question or len(question["samples"]) != 1:
        raise CheckFailed(f"The student should see the question with one sample test: {view}")
    if "10 20" in first.get(path).text:
        raise CheckFailed("A hidden test reached the student.")
    with clock(first, f"{path}/live") as socket:
        if read_clock(socket)["state"] != "not_started":
            raise CheckFailed("The clock should show the student hasn't started yet.")
        for student in (first, second):
            ok(student.post(f"{path}/start"))
        if read_clock(socket)["state"] != "coding":
            raise CheckFailed("The clock didn't show the start.")
    step("the exam page's clock socket showed the start without being asked")
    ok(first.put(f"{path}/code", json={"language": "python", "code": RIGHT}))
    events = {"events": [{"kind": "focus_lost", "at": utcnow().isoformat()}]}
    ok(first.post(f"{path}/events", json=events), 204)
    step("both students started; autosave and integrity events accepted")

    practice = ok(first.post(f"{path}/runs", json={"language": "python", "code": RIGHT}), 202)
    practice = wait_for(
        "the practice run", lambda: graded(ok(first.get(f"{path}/runs/{practice['id']}")))
    )
    if (practice["passed"], practice["total"]) != (1, 1):
        raise CheckFailed(f"The practice run should pass its one sample test: {practice}")
    step("practice run passed the sample test")

    ok(first.post(f"{path}/submit", json={"language": "python", "code": RIGHT}))
    ok(second.put(f"{path}/code", json={"language": "python", "code": WRONG}))
    ok(teacher.post(f"{exam_path}/end"))
    wait = GRACE.total_seconds() + SWEEP_SECONDS
    print(f"  .. exam ended; the server hands in the second answer within {wait:.0f} s")

    # Watched from the teacher's side: the student's own page would hand it in on its next
    # visit, and this checks that the worker does it with nobody asking
    wait_for(
        "the worker to hand in the second answer",
        lambda: ok(teacher.get(exam_path))["sessions"][1]["auto_submitted"],
        timeout=wait + 15,
    )
    second_view = wait_for(
        "the second answer to be graded",
        lambda: graded(ok(second.get(path))["answers"][0]["result"]),
    )
    first_view = wait_for(
        "the first answer to be graded", lambda: graded(ok(first.get(path))["answers"][0]["result"])
    )
    if first_view != {"status": "graded", "passed": 2, "total": 2}:
        raise CheckFailed(f"The right answer should pass both hidden tests: {first_view}")
    if second_view != {"status": "graded", "passed": 0, "total": 2}:
        raise CheckFailed(f"The wrong answer should pass no hidden test: {second_view}")
    step("right answer 2/2 hidden tests; wrong answer handed in at the deadline, 0/2")

    live = ok(teacher.get(exam_path))
    if live["status"] != "ended" or live["sessions"][0]["focus_lost"] != 1:
        raise CheckFailed(f"The teacher's view is off: {live}")
    step("the teacher's view shows the exam ended, both answers and the hint")

    # The two answers differ in one operator, so JPlag must pair them
    def copy_check() -> dict | None:
        view = ok(teacher.get(f"{exam_path}/copy-check"))
        return view if view["status"] in ("done", "failed") else None

    copies = wait_for("the copy check", copy_check, timeout=SWEEP_SECONDS + 90)
    if copies["status"] != "done" or copies["answers"] != 2 or len(copies["pairs"]) != 1:
        raise CheckFailed(f"The copy check should pair the two answers: {copies}")
    similarity = copies["pairs"][0]["similarity"]
    step(f"the copy check ran by itself and paired the two answers ({similarity:.0%} alike)")

    take_viva(teacher, first, exam_path, path, live["sessions"])


def tone() -> bytes:
    """One second of a quiet 440 Hz tone as a WAV file."""
    buffer = io.BytesIO()
    with wave.open(buffer, "wb") as audio:
        audio.setnchannels(1)
        audio.setsampwidth(2)
        audio.setframerate(16000)
        audio.writeframes(
            b"".join(
                struct.pack("<h", int(2000 * math.sin(2 * math.pi * 440 * n / 16000)))
                for n in range(16000)
            )
        )
    return buffer.getvalue()


def take_viva(
    teacher: httpx.Client, student: httpx.Client, exam_path: str, path: str, sessions: list
) -> None:
    questions = wait_for(
        "the viva questions",
        lambda: (
            (view := ok(student.get(f"{path}/viva")))["state"] == "answering" and view["questions"]
        ),
        timeout=VIVA_WAIT.total_seconds() + 30,
    )
    # A spoken answer: one second of tone, so Whisper hears nothing and the student types
    # instead; this checks the upload, the speech lane and the clean-up, not the hearing
    spoken = questions[0]
    ok(
        student.post(
            f"{path}/viva/{spoken['id']}/audio",
            files={"audio": ("answer.wav", tone(), "audio/wav")},
        ),
        202,
    )
    heard = wait_for(
        "the spoken answer to be transcribed",
        lambda: (
            (q := ok(student.get(f"{path}/viva"))["questions"][0])["transcript"] != "pending" and q
        ),
        timeout=300,  # the first time, the worker downloads the Whisper model
    )
    step(f"spoken answer uploaded; transcript {heard['transcript']}: {heard['answer']!r}")
    for question in questions:
        if question["kind"] == "predict":
            # The student's own A + B program prints the sum of the input
            answer = f"It prints {sum(map(int, question['input'].split()))}."
        else:
            answer = "I read both numbers from one line with split, then print their sum."
        ok(student.put(f"{path}/viva/{question['id']}", json={"answer": answer}))
    ok(student.post(f"{path}/viva/finish"))
    kinds = ", ".join(question["kind"] for question in questions)
    step(f"the first student answered the viva ({kinds}) and finished it")

    first, second = (f"{exam_path}/sessions/{session['id']}" for session in sessions)
    wait_for(
        "the second student's viva questions",
        lambda: ok(teacher.get(f"{second}/viva"))["state"] == "viva",
        timeout=VIVA_WAIT.total_seconds() + 120,
    )
    ok(teacher.post(f"{second}/viva/end"))
    review = wait_for(
        "the viva to be scored",
        lambda: (view := ok(teacher.get(f"{first}/viva")))["state"] == "scored" and view,
        timeout=180,
    )
    for question in review["questions"]:
        if question["needs_review"]:
            ok(teacher.put(f"{first}/viva/{question['id']}", json={"score": 1, "reason": "Check"}))
    predict = [q for q in review["questions"] if q["kind"] == "predict"]
    if predict and (predict[0]["score"], predict[0]["scored_by"]) != (2, "sandbox"):
        raise CheckFailed(f"The right prediction should get 2 from the sandbox: {predict[0]}")
    signed = ok(teacher.post(f"{first}/finalise"))
    marks = signed["marks"]
    if marks["final"] is None or marks["final"] != marks["tests"] + marks["viva"]:
        raise CheckFailed(f"The final marks should be tests plus viva: {marks}")
    step(
        f"scored and signed off: {marks['tests']} tests + {marks['viva']} viva of {marks['out_of']}"
    )

    wait_for(
        "the ended viva to be scored",
        lambda: ok(teacher.get(f"{second}/viva"))["state"] == "scored",
        timeout=180,
    )
    other = ok(teacher.post(f"{second}/finalise"))["marks"]
    if (other["tests"], other["viva"]) != (0, 0):
        raise CheckFailed(f"No right answer and no viva answers should give 0 + 0: {other}")
    step("the teacher ended the second student's viva; 0 + 0 signed off")


def make_people(
    db: Session, students: int, kind: str = "exam-check", roll: str = "check"
) -> tuple[User, list[User], str]:
    """A throwaway teacher and students who share one new password, for a check or a drill."""
    tag = uuid.uuid4().hex[:8]
    password = uuid.uuid4().hex
    teacher = User(
        name=kind.replace("-", " ").capitalize(),
        email=f"{kind}-{tag}@example.com",
        role=Role.teacher,
        password_hash=hash_password(password),
    )
    pupils = [
        User(
            name=f"{teacher.name} {n}",
            email=f"{kind}-{tag}-{n}@example.com",
            roll_no=f"{roll}-{tag}-{n}",
            role=Role.student,
            password_hash=hash_password(password),
        )
        for n in range(1, students + 1)
    ]
    db.add_all([teacher, *pupils])
    db.commit()
    return teacher, pupils, password


def clean_up(db: Session, teacher_id: int, ids: list[int]) -> None:
    """Deletes the teacher's exams and problems, the people and the jobs they left behind."""
    submissions = select(Submission.id).where(Submission.user_id.in_(ids))
    db.execute(
        delete(Job).where(
            Job.kind.in_([JobKind.grade, JobKind.detect]), Job.subject_id.in_(submissions)
        )
    )
    sessions = select(ExamSession.id).join(Exam).where(Exam.created_by == teacher_id)
    db.execute(
        delete(Job).where(
            Job.kind.in_([JobKind.viva_questions, JobKind.score_viva]),
            Job.subject_id.in_(sessions),
        )
    )
    checks = select(CopyCheck.id).join(Exam).where(Exam.created_by == teacher_id)
    db.execute(delete(Job).where(Job.kind == JobKind.copy_check, Job.subject_id.in_(checks)))
    db.execute(delete(Exam).where(Exam.created_by == teacher_id))
    for problem in db.scalars(select(Problem).where(Problem.created_by == teacher_id)):
        db.delete(problem)
    db.execute(delete(User).where(User.id.in_(ids)))
    db.commit()


def main() -> int:
    with SessionLocal() as db:
        teacher, students, password = make_people(db, 2)
        ids = [teacher.id, *(student.id for student in students)]
        try:
            print(f"Checking an exam through {API_URL}")
            run(
                sign_in(teacher.email, password),
                *(sign_in(student.roll_no, password) for student in students),
                [student.roll_no for student in students],
            )
            print("Exam check passed.")
            return 0
        except (CheckFailed, httpx.HTTPError) as error:
            print(f"FAILED: {error}")
            return 1
        finally:
            db.rollback()
            clean_up(db, teacher.id, ids)


if __name__ == "__main__":
    sys.exit(main())
