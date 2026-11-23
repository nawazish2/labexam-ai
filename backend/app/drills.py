"""The fallback drills (issue #26): switches parts of the running system off in the middle of
a practice exam and checks that nothing is lost, then puts them back.

    docker compose --profile drills run --rm drills              every drill, about 4 minutes
    docker compose --profile drills run --rm drills sandbox worker   only these

It runs in its own container with the Docker socket, so it can stop and start the other
containers of this setup, and talks to the API like the lab's browsers do. Each drill makes
its own throwaway teacher, students and exam, and everything is deleted at the end.

  restart   the whole server restarts mid-exam: the student's code, clock and sign-in survive
  sandbox   the sandbox is down when a student hands in: the answer waits, then is graded
  worker    the worker is down past the deadline and when the exam ends: the late answer is
            handed in and the copy check runs once it is back
  ollama    Ollama is down: the viva starts with the fallback questions plus a predict
            question, and a silent spoken answer leaves the box for typing

Ollama runs on the laptop itself, outside Docker, so for that drill it asks you to quit it and
start it again. The browser drills (a closed tab, Wi-Fi off, the microphone blocked, https
trust) need a person at a laptop; they are listed in docs/trial-setup.md.
"""

import argparse
import io
import json
import sys
import time
import wave
from collections.abc import Callable
from urllib.parse import quote

import httpx

from app.db import SessionLocal
from app.exam_check import (
    API_URL,
    PROBLEM,
    RIGHT,
    TLS,
    WRONG,
    CheckFailed,
    clean_up,
    graded,
    make_people,
    ok,
    sign_in,
    step,
    wait_for,
)
from app.exams import GRACE
from app.jobs import MAX_ATTEMPTS, RETRY_DELAY
from app.viva import WAIT as VIVA_WAIT
from app.worker import SWEEP_SECONDS

DOCKER_SOCKET = "/var/run/docker.sock"
# Longer than every retry of a job put together, so a drill catches an answer that gives up
# while a service is still coming back
DOWN_SECONDS = sum(RETRY_DELAY.total_seconds() * n for n in range(1, MAX_ATTEMPTS)) + 30
PENDING = ("queued", "grading", "checking")


class Docker:
    """Stops and starts the other containers of this compose project, through the Docker
    Engine API on its socket (no Docker command line needed in the image)."""

    def __init__(self) -> None:
        self.http = httpx.Client(
            transport=httpx.HTTPTransport(uds=DOCKER_SOCKET), base_url="http://docker", timeout=60
        )
        try:
            me = self.http.get(f"/containers/{quote(self.own_id())}/json")
        except httpx.TransportError as error:
            raise CheckFailed(
                f"Can't reach Docker at {DOCKER_SOCKET}; run the drills with "
                "`docker compose --profile drills run --rm drills`"
            ) from error
        me.raise_for_status()
        self.project = me.json()["Config"]["Labels"]["com.docker.compose.project"]

    @staticmethod
    def own_id() -> str:
        with open("/etc/hostname") as file:
            return file.read().strip()

    def container(self, service: str) -> str:
        found = self.containers(f"com.docker.compose.service={service}", stopped=True)
        if not found:
            raise CheckFailed(f"There is no {service} container; is everything up?")
        return found[0]["Id"]

    def containers(self, *labels: str, stopped: bool = False) -> list[dict]:
        labels = (f"com.docker.compose.project={self.project}", *labels)
        filters = json.dumps({"label": labels})
        return self.http.get(
            "/containers/json", params={"all": str(int(stopped)), "filters": filters}
        ).json()

    def running(self) -> list[str]:
        """The services of this project that are running, apart from the drills themselves."""
        services = {c["Labels"]["com.docker.compose.service"] for c in self.containers()}
        return sorted(services - {"drills"})

    def _post(self, service: str, action: str) -> None:
        response = self.http.post(f"/containers/{self.container(service)}/{action}")
        if response.status_code not in (204, 304):
            raise CheckFailed(f"Docker couldn't {action} {service}: {response.text}")

    def stop(self, service: str) -> None:
        self._post(service, "stop")
        print(f"  -- {service} stopped")

    def start(self, service: str) -> None:
        self._post(service, "start")
        print(f"  -- {service} started again")

    def restart(self, service: str) -> None:
        self._post(service, "restart")


def silence() -> bytes:
    """Two seconds of silence as a WAV file: a spoken answer with no words in it."""
    buffer = io.BytesIO()
    with wave.open(buffer, "wb") as audio:
        audio.setnchannels(1)
        audio.setsampwidth(2)
        audio.setframerate(16000)
        audio.writeframes(b"\0\0" * 32000)
    return buffer.getvalue()


def healthy() -> dict | None:
    try:
        response = httpx.get(f"{API_URL}/api/health", timeout=3, verify=TLS)
    except httpx.HTTPError:
        return None
    return response.json() if response.status_code == 200 else None


def hold(what: str, check: Callable[[], str | None], seconds: float) -> None:
    """Checks for `seconds` that nothing goes wrong; `check` returns what went wrong."""
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        if problem := check():
            raise CheckFailed(f"While {what}: {problem}")
        time.sleep(1)


class Drill:
    """A throwaway teacher, students and an A + B exam that is already live."""

    def __init__(self, name: str, students: int) -> None:
        with SessionLocal() as db:
            teacher, pupils, password = make_people(
                db, students, kind=f"drill-{name}", roll="drill"
            )
            self.teacher_id = teacher.id
            self.ids = [teacher.id, *(pupil.id for pupil in pupils)]
            self.rolls = [pupil.roll_no for pupil in pupils]
            self.password = password
            self.teacher_email = teacher.email
        try:
            self.open(name, students)
        except BaseException:
            self.clean_up()  # the people are saved already; don't leave them behind
            raise

    def open(self, name: str, students: int) -> None:
        """Signs everyone in, sets up an A + B problem and starts an exam with them seated."""
        password = self.password
        self.teacher = sign_in(self.teacher_email, password)
        self.students = [sign_in(roll, password) for roll in self.rolls]
        problem = ok(self.teacher.post("/api/problems", json=PROBLEM), 201)
        wait_for(
            "the problem's solution check",
            lambda: graded(
                ok(self.teacher.get(f"/api/problems/{problem['id']}"))["variants"][0]["check"]
            ),
        )
        exam = ok(
            self.teacher.post(
                "/api/exams",
                json={
                    "title": f"Drill: {name}",
                    "questions": [{"problem_id": problem["id"]}],
                    "duration_minutes": 30,
                    "languages": ["python"],
                    "rows": 1,
                    "cols": students,
                },
            ),
            201,
        )
        self.exam = f"/api/exams/{exam['id']}"
        self.path = f"/api/student/exams/{exam['id']}"
        ok(
            self.teacher.put(
                f"{self.exam}/seats", json={"students": [{"roll_no": r} for r in self.rolls]}
            )
        )
        ok(self.teacher.post(f"{self.exam}/start"))
        for student in self.students:
            ok(student.post(f"{self.path}/start"))

    def view(self, n: int = 0) -> dict:
        return ok(self.students[n].get(self.path))

    def sessions(self) -> list[dict]:
        return ok(self.teacher.get(self.exam))["sessions"]

    def result(self, n: int = 0) -> dict | None:
        return graded(self.view(n)["answers"][0]["result"])

    def clean_up(self) -> None:
        with SessionLocal() as db:
            clean_up(db, self.teacher_id, self.ids)


def expect_graded(result: dict, passed: int) -> None:
    if result != {"status": "graded", "passed": passed, "total": 2}:
        raise CheckFailed(f"The answer should be graded {passed}/2: {result}")


def wait_healthy(timeout: float = 120) -> dict:
    return wait_for("the API to come back", healthy, timeout=timeout)


# The drills ---------------------------------------------------------------------------------


def drill_restart(docker: Docker, drill: Drill) -> None:
    ok(drill.students[0].put(f"{drill.path}/code", json={"language": "python", "code": RIGHT}))
    before = drill.view()
    # All at once and in no order, like a laptop that restarts: the API may come up before
    # the database and must start itself again until it answers
    services = docker.running()
    for service in services:
        docker.restart(service)
    print(f"  -- restarted {', '.join(services)}")
    wait_healthy()
    # The same browser, with its login cookie from before the restart
    after = drill.view()
    if after["answers"][0]["code"] != RIGHT or after["deadline"] != before["deadline"]:
        raise CheckFailed(f"The code or the clock changed across the restart: {after}")
    step("after the restart the student is still signed in, with the same code and deadline")
    sign_in(drill.rolls[0], drill.password)
    step("signing in again works too")
    ok(drill.students[0].post(f"{drill.path}/submit", json={"language": "python", "code": RIGHT}))
    expect_graded(wait_for("the answer to be graded", drill.result), 2)
    step("handed in after the restart and graded 2/2")


def drill_sandbox(docker: Docker, drill: Drill) -> None:
    docker.stop("sandbox")
    try:
        practice = drill.students[0].post(
            f"{drill.path}/runs", json={"language": "python", "code": RIGHT}
        )
        if practice.status_code >= 500:
            raise CheckFailed(f"A practice run with the sandbox down gave {practice.status_code}")
        ok(
            drill.students[0].post(
                f"{drill.path}/submit", json={"language": "python", "code": RIGHT}
            )
        )

        def lost() -> str | None:
            result = drill.view()["answers"][0]["result"]
            if result is None or result["status"] not in PENDING:
                return f"the answer shows {result} instead of waiting"
            return None

        hold("the sandbox is down", lost, DOWN_SECONDS)
        status = drill.view()["answers"][0]["result"]["status"]
        step(f"the answer waited as {status!r} for {DOWN_SECONDS:.0f} s")
    finally:
        docker.start("sandbox")
    expect_graded(wait_for("the answer to be graded", drill.result, timeout=90), 2)
    step("graded 2/2 once the sandbox was back")
    if practice.status_code == 202:
        run = wait_for(
            "the practice run",
            lambda: graded(ok(drill.students[0].get(f"{drill.path}/runs/{practice.json()['id']}"))),
            timeout=90,
        )
        step(f"the practice run from while it was down finished too ({run['status']})")


def drill_worker(docker: Docker, drill: Drill) -> None:
    first, second = drill.students
    ok(first.post(f"{drill.path}/submit", json={"language": "python", "code": RIGHT}))
    expect_graded(wait_for("the first answer to be graded", drill.result), 2)
    ok(second.put(f"{drill.path}/code", json={"language": "python", "code": WRONG}))
    docker.stop("worker")
    try:
        ok(drill.teacher.post(f"{drill.exam}/end"))
        past = GRACE.total_seconds() + SWEEP_SECONDS + 5

        def early() -> str | None:
            check = ok(drill.teacher.get(f"{drill.exam}/copy-check"))
            if check["status"] in ("done", "failed"):
                return f"the copy check says {check['status']} with no worker"
            return None

        hold("the worker is down", early, past)
        check = ok(drill.teacher.get(f"{drill.exam}/copy-check"))["status"]
        late = drill.sessions()[1]
        step(
            f"{past:.0f} s past the deadline with no worker: the late answer is "
            f"{'handed in' if late['auto_submitted'] else 'not handed in yet'}, "
            f"the copy check is {check!r}"
        )
    finally:
        docker.start("worker")
    wait_for(
        "the worker to hand in the late answer",
        lambda: drill.sessions()[1]["auto_submitted"],
        timeout=60,
    )
    expect_graded(wait_for("the late answer to be graded", lambda: drill.result(1), timeout=60), 0)
    step("once it was back, the late answer was handed in and graded 0/2")

    def copy_check() -> dict | None:
        view = ok(drill.teacher.get(f"{drill.exam}/copy-check"))
        return view if view["status"] in ("done", "failed") else None

    copies = wait_for("the copy check", copy_check, timeout=SWEEP_SECONDS + 120)
    if copies["status"] != "done" or len(copies["pairs"]) != 1:
        raise CheckFailed(f"The copy check should pair the two answers: {copies}")
    step(f"the copy check ran and paired the answers ({copies['pairs'][0]['similarity']:.0%})")
    marks = drill.sessions()[0]["marks"]
    if marks["tests"] != 10:
        raise CheckFailed(f"The copy check must not change marks: {marks}")
    step("marks unchanged by the copy check")


def ask(prompt: str) -> None:
    if not sys.stdin.isatty():
        raise CheckFailed(f"{prompt}, but no one is at the keyboard; run with a terminal")
    input(f"  >> {prompt}, then press Enter ")


def drill_ollama(docker: Docker, drill: Drill) -> None:
    was_up = (wait_healthy())["ollama"] != "down"
    if was_up:
        ask("Quit Ollama now (menu bar icon -> Quit Ollama)")
        wait_for("Ollama to stop", lambda: healthy() and healthy()["ollama"] == "down", timeout=60)
    else:
        step("Ollama is already down")
    try:
        ok(
            drill.students[0].post(
                f"{drill.path}/submit", json={"language": "python", "code": RIGHT}
            )
        )
        expect_graded(wait_for("the answer to be graded", drill.result), 2)
        start = time.monotonic()
        questions = wait_for(
            "the viva questions",
            lambda: (
                (view := ok(drill.students[0].get(f"{drill.path}/viva")))["state"] == "answering"
                and view["questions"]
            ),
            timeout=VIVA_WAIT.total_seconds() + 30,
        )
        kinds = [question["kind"] for question in questions]
        if "predict" not in kinds or "fallback" not in kinds:
            raise CheckFailed(f"Without Ollama the viva should be fallbacks plus predict: {kinds}")
        step(f"the viva started after {time.monotonic() - start:.0f} s with {', '.join(kinds)}")

        spoken = questions[0]
        ok(
            drill.students[0].post(
                f"{drill.path}/viva/{spoken['id']}/audio",
                files={"audio": ("answer.wav", silence(), "audio/wav")},
            ),
            202,
        )
        heard = wait_for(
            "the spoken answer",
            lambda: (
                (q := ok(drill.students[0].get(f"{drill.path}/viva"))["questions"][0])["transcript"]
                != "pending"
                and q
            ),
            timeout=300,
        )
        if heard["transcript"] != "failed" or heard["answer"]:
            raise CheckFailed(f"A silent recording should leave the answer for typing: {heard}")
        step("a silent spoken answer came back as not heard, so the student types instead")
        for question in questions:
            answer = (
                f"It prints {sum(map(int, question['input'].split()))}."
                if question["kind"] == "predict"
                else "I read both numbers with split and print their sum."
            )
            ok(
                drill.students[0].put(
                    f"{drill.path}/viva/{question['id']}", json={"answer": answer}
                )
            )
        ok(drill.students[0].post(f"{drill.path}/viva/finish"))
        step("typed answers were accepted, including for the spoken question")
        session = drill.sessions()[0]["id"]
        review = wait_for(
            "the viva to be scored",
            lambda: (
                (v := ok(drill.teacher.get(f"{drill.exam}/sessions/{session}/viva")))["state"]
                == "scored"
                and v
            ),
            timeout=180,
        )
        predict = next(q for q in review["questions"] if q["kind"] == "predict")
        if (predict["score"], predict["scored_by"]) != (2, "sandbox"):
            raise CheckFailed(f"The sandbox should score the prediction 2: {predict}")
        waiting = sum(q["needs_review"] for q in review["questions"])
        step(f"predict scored 2 by the sandbox; {waiting} answer(s) wait for the teacher's score")
    finally:
        if was_up:
            ask("Start Ollama again")
            wait_for(
                "Ollama to come back",
                lambda: healthy() and healthy()["ollama"] == "ok",
                timeout=120,
            )
            step("Ollama is back")


DRILLS = {
    "restart": (drill_restart, 1),
    "sandbox": (drill_sandbox, 1),
    "worker": (drill_worker, 2),
    "ollama": (drill_ollama, 1),
}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("drills", nargs="*", help=f"any of {', '.join(DRILLS)} (default: all)")
    names = parser.parse_args().drills or list(DRILLS)
    if unknown := set(names) - set(DRILLS):
        parser.error(f"no such drill: {', '.join(sorted(unknown))}")
    try:
        docker = Docker()
        health = wait_healthy(timeout=30)
    except CheckFailed as error:
        print(f"FAILED: {error}")
        return 1
    print(
        f"Fallback drills through {API_URL} (sandbox {health['sandbox']}, "
        f"Ollama {health['ollama']}, detector {health['detector']})"
    )
    failed = []
    for name in names:
        run, students = DRILLS[name]
        print(f"\n{name}")
        drill = None
        try:
            drill = Drill(name, students)
            run(docker, drill)
        except Exception as error:  # report it, put things back and go on to the next drill
            print(f"  FAILED: {error}")
            failed.append(name)
        finally:
            # A drill that failed half way may have left a service off
            try:
                for service in ("sandbox", "worker"):
                    if service not in docker.running():
                        docker.start(service)
                wait_healthy()
                if drill is not None:
                    drill.clean_up()
            except Exception as error:
                print(f"  FAILED to put things back: {error}")
                failed.append(name)
                break
    print()
    if failed:
        print(f"Drills failed: {', '.join(failed)}")
        return 1
    print("Every drill passed.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
