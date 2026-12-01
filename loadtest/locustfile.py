"""Load test (issue #17): 30 students sitting the same exam, all handing in at once, while the
teacher's live view refreshes. Set up the exam first, then run Locust in Docker:

    docker compose exec api python -m app.seed load
    LOADTEST_PASSWORD=<the password it printed> docker compose --profile loadtest run --rm loadtest

Each virtual student signs in, opens the exam, starts it and types for a while: an autosave
every 10 seconds (the exam page's rhythm), a focus-lost event now and then, and one practice
run on the sample test. Then every student hands in at the same moment and waits for the
hidden-test result. Besides the usual request times, Locust reports two made-up requests:

    WAIT practice run   from asking for a practice run until its result is in
    WAIT graded answer  from handing in until the hidden tests have been run

The second is the number the report needs: how long a student waits for marks when the whole
lab hands in together. CSV files land in docs/results/ (loadtest_stats.csv and friends).

Against another server, such as the deployed site, the exam is set up through its API instead
(`python -m app.rounds load`, which writes the students' logins to a file), and Locust is
pointed at it:

    LOADTEST_HOST=https://labexam.example.org LOADTEST_SETUP=/mnt/loadtest/logins/<tag>.json \
    LOADTEST_TEACHER=<email> LOADTEST_TEACHER_PASSWORD=<password> \
    docker compose --profile loadtest run --rm --no-deps loadtest

scripts/test-round.sh does all of that for a test round (docs/test-rounds.md).
"""

import itertools
import json
import os
import random
import time
from datetime import UTC, datetime

import gevent
from locust import HttpUser, between, constant, events, task
from locust.exception import StopUser

PASSWORD = os.environ.get("LOADTEST_PASSWORD", "")
TEACHER = os.environ.get("LOADTEST_TEACHER") or "loadtest-teacher@example.com"
TEACHER_PASSWORD = os.environ.get("LOADTEST_TEACHER_PASSWORD") or PASSWORD
# From `python -m app.rounds load`: the exam's title and each student's own login
SETUP = os.environ.get("LOADTEST_SETUP", "")
EXAM_TITLE = os.environ.get("LOADTEST_EXAM", "Load test")
LOGINS: list[tuple[str, str]] = []
if SETUP:
    with open(SETUP, encoding="utf-8") as file:
        setup = json.load(file)
    EXAM_TITLE = setup["exam_title"]
    LOGINS = [(student["login"], student["password"]) for student in setup["students"]]
# How long everyone types before the whole lab hands in together
TYPING_SECONDS = float(os.environ.get("LOADTEST_TYPING_SECONDS", "60"))
AUTOSAVE_SECONDS = 10
RESULT_TIMEOUT = 180

ANSWERS = {
    "python": "a, b = map(int, input().split())\nprint(a + b)\n",
    "cpp": (
        "#include <iostream>\nint main() {\n    long long a, b;\n"
        "    std::cin >> a >> b;\n    std::cout << a + b << std::endl;\n}\n"
    ),
    "java": (
        "import java.util.Scanner;\n\npublic class Main {\n"
        "    public static void main(String[] args) {\n"
        "        Scanner in = new Scanner(System.in);\n"
        "        long a = in.nextLong(), b = in.nextLong();\n"
        "        System.out.println(a + b);\n    }\n}\n"
    ),
}
# Most of a lab writes Python or C++; Java's compile step makes it the heaviest to grade
LANGUAGE_MIX = ["python"] * 5 + ["cpp"] * 3 + ["java"] * 2

# Each virtual student takes the next login
logins = iter(LOGINS) if LOGINS else ((f"LT{n:03d}", PASSWORD) for n in itertools.count(1))
hand_in_at = 0.0


@events.test_start.add_listener
def set_the_moment(environment, **_):
    global hand_in_at
    if not PASSWORD and not LOGINS:
        raise SystemExit(
            "Set LOADTEST_PASSWORD to the password `python -m app.seed load` printed, "
            "or LOADTEST_SETUP to the file `python -m app.rounds load` wrote."
        )
    hand_in_at = time.time() + TYPING_SECONDS


def now() -> str:
    return datetime.now(UTC).isoformat()


def record_wait(environment, name: str, started: float, error: Exception | None = None) -> None:
    """Reports a wait as if it were a request, so it shows up in Locust's tables and CSVs."""
    environment.events.request.fire(
        request_type="WAIT",
        name=name,
        response_time=(time.time() - started) * 1000,
        response_length=0,
        exception=error,
        context={},
    )


class Student(HttpUser):
    weight = 30
    wait_time = constant(0)

    def on_start(self):
        try:
            self.roll, password = next(logins)
        except StopIteration:
            raise StopUser("More virtual students than logins in LOADTEST_SETUP.") from None
        self.client.post(
            "/api/auth/login",
            json={"login": self.roll, "password": password},
            name="sign in",
        ).raise_for_status()
        exams = self.client.get("/api/student/exams", name="my exams").json()
        matching = [exam for exam in exams if exam["title"] == EXAM_TITLE]
        if not matching:
            raise StopUser(f"{self.roll} isn't seated in {EXAM_TITLE!r}.")
        self.path = f"/api/student/exams/{matching[0]['exam_id']}"
        self.client.get(self.path, name="open exam")
        self.client.post(f"{self.path}/start", name="start")
        self.language = random.choice(LANGUAGE_MIX)

    def wait(self, seconds: float) -> None:
        gevent.sleep(max(0.0, seconds))

    def code(self, typed: float) -> str:
        """The answer as far as the student has typed it."""
        full = ANSWERS[self.language]
        return full[: max(1, int(len(full) * min(typed, 1.0)))]

    def save(self, code: str) -> None:
        self.client.put(
            f"{self.path}/code",
            json={"language": self.language, "code": code},
            name="autosave",
        )

    def practice_run(self) -> None:
        started = time.time()
        with self.client.post(
            f"{self.path}/runs",
            json={"language": self.language, "code": ANSWERS[self.language]},
            name="practice run",
            catch_response=True,
        ) as response:
            if response.status_code != 202:
                response.failure(f"{response.status_code}: {response.text}")
                return
            run_id = response.json()["id"]
        self.until_done(f"{self.path}/runs/{run_id}", "poll practice run", "practice run", started)

    def until_done(self, path: str, poll_name: str, wait_name: str, started: float) -> dict | None:
        while time.time() - started < RESULT_TIMEOUT:
            self.wait(1)
            body = self.client.get(path, name=poll_name).json()
            result = body["answers"][0]["result"] if "answers" in body else body
            if result and result.get("status") not in ("queued", "grading"):
                error = None
                if (
                    result.get("status") != "graded"
                    or result.get("passed") is None
                    or result.get("total") is None
                    or result["total"] <= 0
                ):
                    error = AssertionError(f"Grading did not complete successfully: {result}")
                record_wait(self.environment, wait_name, started, error)
                return result if error is None else None
        record_wait(self.environment, wait_name, started, TimeoutError("no result in time"))
        return None

    @task
    def sit_the_exam(self):
        # Spread out like real typing, so autosaves don't all land in the same instant
        self.wait(random.uniform(0, AUTOSAVE_SECONDS))
        saves = 0
        ran = False
        while time.time() < hand_in_at - AUTOSAVE_SECONDS:
            saves += 1
            typed = (time.time() - (hand_in_at - TYPING_SECONDS)) / TYPING_SECONDS
            self.save(self.code(typed + 0.2))
            if random.random() < 0.15:
                self.client.post(
                    f"{self.path}/events",
                    json={"events": [{"kind": "focus_lost", "at": now()}]},
                    name="integrity events",
                )
            if not ran and typed > 0.5:
                ran = True
                self.practice_run()
            else:
                self.wait(AUTOSAVE_SECONDS)

        # The whole lab hands in together
        self.wait(hand_in_at - time.time())
        started = time.time()
        with self.client.post(
            f"{self.path}/submit",
            json={"language": self.language, "code": ANSWERS[self.language]},
            name="hand in",
            catch_response=True,
        ) as response:
            if response.status_code != 200:
                response.failure(f"{response.status_code}: {response.text}")
                raise StopUser()
        result = self.until_done(self.path, "poll result", "graded answer", started)
        if result and result.get("passed") != result.get("total"):
            # A right answer that fails means grading broke under load
            record_wait(
                self.environment,
                "right answer passes",
                started,
                AssertionError(f"{self.roll} ({self.language}) got {result}"),
            )
        raise StopUser()


class Teacher(HttpUser):
    """The live view, which refreshes the whole seat grid every few seconds."""

    weight = 1
    fixed_count = 1
    wait_time = between(3, 4)

    def on_start(self):
        self.client.post(
            "/api/auth/login",
            json={"login": TEACHER, "password": TEACHER_PASSWORD},
            name="sign in",
        ).raise_for_status()
        exams = self.client.get("/api/exams", name="teacher exams").json()
        self.exam_id = next(exam["id"] for exam in exams if exam["title"] == EXAM_TITLE)

    @task
    def live_view(self):
        exam = self.client.get(f"/api/exams/{self.exam_id}", name="live view").json()
        if all(
            s["state"] != "coding" and s["answers"][0]["status"] for s in exam["sessions"]
        ) and all(s["answers"][0]["status"] not in ("queued", "grading") for s in exam["sessions"]):
            # Everyone has handed in and been graded: the test is over
            self.environment.runner.quit()
