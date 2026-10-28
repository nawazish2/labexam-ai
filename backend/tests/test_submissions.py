from sqlalchemy import select

from app.grading import grade
from app.models import Job, JobStatus
from tests.fakes import FakeSandbox, adds, ran

SOURCE = "a, b = map(int, input().split())\nprint(a + b)\n"


def run(api, variant_id: int, source: str = SOURCE, language: str = "python"):
    return api.post(
        f"/api/variants/{variant_id}/submissions", json={"language": language, "source": source}
    )


def test_a_teacher_run_is_queued(as_teacher, variant):
    response = run(as_teacher, variant.id)

    assert response.status_code == 202
    submission = response.json()
    assert submission["kind"] == "teacher_run"
    assert submission["status"] == "queued"
    assert (submission["passed"], submission["marks"], submission["results"]) == (None, None, [])


def test_results_show_each_test_in_order(as_teacher, sqlite_db, variant):
    submission_id = run(as_teacher, variant.id).json()["id"]
    wrong_on_last = FakeSandbox(lambda stdin: ran("1\n") if stdin == "-4 4\n" else adds(stdin))
    grade(sqlite_db, submission_id, wrong_on_last)

    submission = as_teacher.get(f"/api/submissions/{submission_id}").json()

    assert submission["status"] == "graded"
    assert (submission["passed"], submission["total"], submission["marks"]) == (1, 2, 5.0)
    assert [
        (result["position"], result["sample"], result["verdict"], result["output"])
        for result in submission["results"]
    ] == [
        (0, True, "passed", "5\n"),
        (1, False, "passed", "30\n"),
        (2, False, "wrong_answer", "1\n"),
    ]
    assert submission["results"][2]["expected_output"] == "0\n"


def test_code_that_cant_be_run_is_refused(as_teacher, variant):
    assert run(as_teacher, variant.id, language="rust").status_code == 422
    assert run(as_teacher, variant.id, source="").status_code == 422
    assert run(as_teacher, 999).status_code == 404
    assert as_teacher.get("/api/submissions/999").status_code == 404


def test_grading_again_queues_a_new_job(as_teacher, sqlite_db, variant):
    submission_id = run(as_teacher, variant.id).json()["id"]

    busy = as_teacher.post(f"/api/submissions/{submission_id}/regrade")
    assert busy.status_code == 409

    grade(sqlite_db, submission_id, FakeSandbox())
    response = as_teacher.post(f"/api/submissions/{submission_id}/regrade")

    assert response.status_code == 202
    assert response.json()["status"] == "queued"
    pending = sqlite_db.scalars(
        select(Job).where(Job.subject_id == submission_id, Job.status == JobStatus.pending)
    ).all()
    assert len(pending) == 2  # the first one was graded by hand above, not by the worker


def test_a_signed_off_answer_must_be_reopened_before_regrading(
    as_teacher, simran, exam_path, live, scored
):
    session_path = f"/api/exams/{live['id']}/sessions/{scored.id}"
    assert as_teacher.post(f"{session_path}/finalise").status_code == 200
    marks = simran.get(f"{exam_path}/marks").json()
    regrade_path = f"/api/submissions/{scored.submission_id}/regrade"

    refused = as_teacher.post(regrade_path)

    assert refused.status_code == 409
    assert "Reopen" in refused.json()["detail"]
    assert simran.get(f"{exam_path}/marks").json() == marks
    assert as_teacher.get(f"/api/submissions/{scored.submission_id}").json()["status"] == "graded"
    assert (
        as_teacher.post(
            f"{session_path}/reopen", json={"reason": "Check the grading again"}
        ).status_code
        == 200
    )
    assert as_teacher.post(regrade_path).status_code == 202
