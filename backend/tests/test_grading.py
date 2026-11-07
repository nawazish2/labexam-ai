import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.api.submissions import get_grader
from app.db import Base, get_db
from app.grading import grade, marks, resume_unfinished, same_output
from app.main import app
from app.models import Job, JobStatus, Submission, User
from app.sandbox import RunResult, SandboxError
from app.seed import seed


def run_result(stdout: str, status: str = "Accepted") -> RunResult:
    return RunResult(
        status=status, stdout=stdout, stderr="", exit_status=0, time_ms=5, memory_kb=900
    )


class FakeSandbox:
    """Answers the seed problem's five tests (sum of two numbers) with `outputs`."""

    def __init__(self, outputs: list[RunResult] | None = None, fail_times: int = 0) -> None:
        self.outputs = outputs
        self.fail_times = fail_times
        self.calls = 0

    def run_tests(self, language, source, stdins, **limits):
        self.calls += 1
        if self.calls <= self.fail_times:
            raise SandboxError("sandbox down")
        return self.outputs


RIGHT = ["5\n", "30\n", "0\n", "3000000\n", "0\n"]


@pytest.fixture
def db():
    engine = create_engine(
        "sqlite://", poolclass=StaticPool, connect_args={"check_same_thread": False}
    )
    Base.metadata.create_all(engine)
    with Session(engine) as session:
        seed(session)
        yield session


@pytest.fixture
def api(db):
    sandbox = FakeSandbox([run_result(out) for out in RIGHT])
    app.dependency_overrides[get_db] = lambda: db
    app.dependency_overrides[get_grader] = lambda: lambda job_id: grade(db, sandbox, job_id)
    yield TestClient(app)
    app.dependency_overrides.clear()


def sign_in(client: TestClient, email: str) -> TestClient:
    response = client.post("/api/auth/login", json={"email": email, "password": "labexam"})
    assert response.status_code == 200
    return client


def submit(client: TestClient, source: str = "print(1)") -> dict:
    response = client.post(
        "/api/submissions", json={"problem_id": 1, "language": "python", "source": source}
    )
    assert response.status_code == 201
    return response.json()


def test_same_output_ignores_trailing_space_and_final_newline():
    assert same_output("5  \n\n", "5\n")
    assert same_output("1 2\n3", "1 2\n3\n")
    assert not same_output("5", "6")
    assert not same_output(" 5", "5")


def test_marks_is_share_of_tests_passed():
    assert marks(3, 4) == 75
    assert marks(0, 5) == 0
    assert marks(0, 0) == 0


def test_all_tests_pass(db):
    job = Job(kind="grade", ref_id=1, status=JobStatus.pending)
    db.add(Submission(user_id=2, problem_id=1, language="python", source="x"))
    db.add(job)
    db.commit()

    grade(db, FakeSandbox([run_result(out) for out in RIGHT]), job.id)

    sub = db.get(Submission, 1)
    assert (sub.marks, sub.tests_passed, sub.tests_total) == (100, 5, 5)
    assert job.status == JobStatus.done


def test_wrong_answer_and_runtime_error_lose_tests(db):
    job = Job(kind="grade", ref_id=1, status=JobStatus.pending)
    db.add(Submission(user_id=2, problem_id=1, language="python", source="x"))
    db.add(job)
    db.commit()
    runs = [
        run_result("5\n"),
        run_result("31\n"),  # wrong answer
        run_result("0\n", status="Time Limit Exceeded"),  # right output, but did not finish
        run_result("3000000\n"),
        run_result("0\n"),
    ]

    grade(db, FakeSandbox(runs), job.id)

    assert db.get(Submission, 1).marks == 60


def test_compile_error_gives_zero_marks_and_keeps_message(db):
    job = Job(kind="grade", ref_id=1, status=JobStatus.pending)
    db.add(Submission(user_id=2, problem_id=1, language="cpp", source="x"))
    db.add(job)
    db.commit()
    broken = RunResult("Compile Error", "", "error: expected ';'", 1, 0, 0)

    grade(db, FakeSandbox([broken] * 5), job.id)

    sub = db.get(Submission, 1)
    assert sub.marks == 0
    assert "expected ';'" in sub.compile_error
    assert job.status == JobStatus.done


def test_sandbox_failure_is_retried_once(db):
    job = Job(kind="grade", ref_id=1, status=JobStatus.pending)
    db.add(Submission(user_id=2, problem_id=1, language="python", source="x"))
    db.add(job)
    db.commit()
    sandbox = FakeSandbox([run_result(out) for out in RIGHT], fail_times=1)

    grade(db, sandbox, job.id)

    assert sandbox.calls == 2
    assert job.status == JobStatus.done
    assert db.get(Submission, 1).marks == 100


def test_second_sandbox_failure_marks_job_failed_without_marks(db):
    job = Job(kind="grade", ref_id=1, status=JobStatus.pending)
    db.add(Submission(user_id=2, problem_id=1, language="python", source="x"))
    db.add(job)
    db.commit()

    grade(db, FakeSandbox(fail_times=2), job.id)

    assert job.status == JobStatus.failed
    assert "sandbox down" in job.error
    assert db.get(Submission, 1).marks is None


def test_student_submits_and_reads_marks_without_hidden_details(api):
    sign_in(api, "student1@labexam.test")

    created = submit(api)
    result = api.get(f"/api/submissions/{created['id']}").json()

    assert result["status"] == "done"
    assert result["marks"] == 100
    sample, hidden = result["tests"][0], result["tests"][2]
    assert sample["is_sample"] and sample["stdin"] == "2 3\n"
    assert not hidden["is_sample"]
    assert hidden["passed"]
    assert hidden["stdin"] is None and hidden["expected_stdout"] is None
    assert hidden["stdout"] is None


def test_teacher_sees_hidden_test_details(api):
    sign_in(api, "student1@labexam.test")
    submit(api)
    api.post("/api/auth/logout")
    sign_in(api, "teacher@labexam.test")

    result = api.get("/api/submissions/1").json()

    assert result["tests"][2]["stdin"] == "-4 4\n"


def test_student_gets_404_for_another_students_submission(api):
    sign_in(api, "student1@labexam.test")
    submit(api)
    api.post("/api/auth/logout")
    sign_in(api, "student2@labexam.test")

    assert api.get("/api/submissions/1").status_code == 404
    assert api.get("/api/submissions").json() == []


def test_teacher_lists_every_submission(api):
    sign_in(api, "student1@labexam.test")
    submit(api)
    api.post("/api/auth/logout")
    sign_in(api, "student2@labexam.test")
    submit(api)
    api.post("/api/auth/logout")
    sign_in(api, "teacher@labexam.test")

    assert len(api.get("/api/submissions").json()) == 2


def test_teacher_cannot_submit(api):
    sign_in(api, "teacher@labexam.test")

    response = api.post(
        "/api/submissions", json={"problem_id": 1, "language": "python", "source": "x"}
    )

    assert response.status_code == 403


def test_unknown_language_is_rejected(api):
    sign_in(api, "student1@labexam.test")

    response = api.post(
        "/api/submissions", json={"problem_id": 1, "language": "cobol", "source": "x"}
    )

    assert response.status_code == 422


def test_seed_is_safe_to_run_twice(db):
    seed(db)

    assert len(db.scalars(select(User)).all()) == 3


def test_restart_resumes_a_job_that_was_running(db):
    running = Job(kind="grade", ref_id=1, status=JobStatus.running)
    finished = Job(kind="grade", ref_id=2, status=JobStatus.done)
    db.add_all(
        [
            Submission(user_id=2, problem_id=1, language="python", source="x"),
            Submission(user_id=2, problem_id=1, language="python", source="x", marks=100),
            running,
            finished,
        ]
    )
    db.commit()

    resume_unfinished(db, FakeSandbox([run_result(out) for out in RIGHT]))

    assert running.status == JobStatus.done
    assert db.get(Submission, 1).marks == 100
    assert finished.status == JobStatus.done
