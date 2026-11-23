"""Python ML labs: data files next to the program, and outputs compared with a tolerance."""

import json

import httpx
import pytest
from sqlalchemy import select

from app import variants
from app.grading import grade, same_output
from app.models import DataFile, Submission, SubmissionKind
from app.sandbox import SandboxClient
from tests.fakes import FakeLLM, FakeSandbox, ran
from tests.fakes import variant_answer as answer

MARKS = "hours,marks\n1,40\n2,52\n3,61\n4,70\n5,83\n6,90\n7,97\n"
FIT = "import pandas as pd\nprint(round(pd.read_csv('marks.csv').corr().iloc[0, 1], 3))\n"


@pytest.mark.parametrize(
    ("actual", "expected", "checker", "tolerance", "same"),
    [
        ("0.96", "0.97", "exact", 0.01, False),
        ("0.96", "0.97", "close", 0.01, True),
        ("0.98\n", "0.97", "close", 0.01, True),
        ("0.95", "0.97", "close", 0.01, False),
        ("accuracy 0.91", "accuracy 0.9", "close", 0.01, True),
        ("score 0.91", "accuracy 0.91", "close", 0.01, False),  # words stay exact
        ("1e-3", "0.001", "close", 0, True),
        ("0.91 0.5", "0.91", "close", 0.01, False),  # one number too many
        ("0.99", "0.9", "at_least", 0, True),
        ("0.89", "0.9", "at_least", 0, False),
        ("0.89", "0.9", "at_least", 0.02, True),
        ("nan", "0.9", "at_least", 0.5, False),
        ("2", "2.0", "close", 0, True),
        ("1000000000999", "1000000000000", "close", 0.01, False),
        ("999999999001", "1000000000000", "at_least", 0, False),
        ("0.30000000000000004", "0.3", "close", 0, True),
    ],
)
def test_checkers(actual, expected, checker, tolerance, same):
    assert same_output(actual, expected, checker, tolerance) is same


def test_data_files_are_uploaded_once_and_given_to_every_run():
    uploads, runs, deleted = [], [], []

    def handler(request: httpx.Request) -> httpx.Response:
        if request.method == "DELETE":
            deleted.append(request.url.path.removeprefix("/file/"))
            return httpx.Response(200, json=None)
        if request.url.path == "/file":
            uploads.append(request.content)
            return httpx.Response(200, json=f"DATA{len(uploads)}")
        runs.append(json.loads(request.content)["cmd"][0])
        files = {"stdout": "0.99\n", "stderr": ""}
        return httpx.Response(200, json=[{"status": "Accepted", "exitStatus": 0, "files": files}])

    client = SandboxClient("http://sandbox", transport=httpx.MockTransport(handler))
    batch = client.run_tests("python", FIT, ["", "\n"], files={"marks.csv": MARKS})

    assert [run.stdout for run in batch.runs] == ["0.99\n", "0.99\n"]
    assert len(uploads) == 1 and b'filename="marks.csv"' in uploads[0]
    for cmd in runs:
        assert cmd["copyIn"]["marks.csv"] == {"fileId": "DATA1"}
        assert "JOBLIB_MULTIPROCESSING=0" in cmd["env"]
    assert deleted == ["DATA1"]


def ml_body(**changes) -> dict:
    return {
        "title": "Marks correlation",
        "statement": "Print the correlation between hours studied and marks in marks.csv.",
        "solution": FIT,
        "solution_language": "python",
        "time_limit_ms": 5000,
        "memory_limit_mb": 512,
        "tests": [
            {"input": "", "expected_output": "0.998\n", "sample": True},
            {"input": "\n", "expected_output": "0.998\n"},
        ],
        "checker": "close",
        "tolerance": 0.01,
        "files": [{"name": "marks.csv", "content": MARKS}],
        **changes,
    }


@pytest.fixture
def ml_problem(as_teacher) -> dict:
    response = as_teacher.post("/api/problems", json=ml_body())
    assert response.status_code == 201, response.text
    return response.json()


def test_a_problem_keeps_its_data_files_and_checker(as_teacher, sqlite_db, ml_problem):
    assert (ml_problem["checker"], ml_problem["tolerance"]) == ("close", 0.01)
    [file] = ml_problem["files"]
    assert (file["name"], file["size"], file["lines"]) == ("marks.csv", len(MARKS), 8)
    assert file["preview"] == "\n".join(MARKS.splitlines()[:6])
    summary = as_teacher.get("/api/problems").json()[0]
    assert summary["data_files"] == 1

    # The check runs the solution with the file next to it, and compares with the tolerance
    sandbox = FakeSandbox(lambda stdin: ran("0.991\n"))
    grade(sqlite_db, ml_problem["variants"][0]["check"]["submission_id"], sandbox)
    assert sandbox.calls[0]["files"] == {"marks.csv": MARKS}
    checked = as_teacher.get(f"/api/problems/{ml_problem['id']}").json()
    assert checked["variants"][0]["check"]["status"] == "passed"


def test_a_file_sent_without_content_keeps_the_saved_one(as_teacher, sqlite_db, ml_problem):
    path = f"/api/problems/{ml_problem['id']}"
    kept = ml_body(files=[{"name": "marks.csv"}, {"name": "notes.txt", "content": "hi\n"}])
    saved = as_teacher.put(path, json=kept).json()
    assert [file["name"] for file in saved["files"]] == ["marks.csv", "notes.txt"]
    files = sqlite_db.scalars(select(DataFile).order_by(DataFile.name)).all()
    assert [file.content for file in files] == [MARKS, "hi\n"]

    replaced = as_teacher.put(path, json=ml_body(files=[{"name": "marks.csv", "content": "a\n"}]))
    assert [file["size"] for file in replaced.json()["files"]] == [2]
    assert as_teacher.put(path, json=ml_body(files=[])).json()["files"] == []

    missing = as_teacher.put(path, json=ml_body(files=[{"name": "other.csv"}]))
    assert missing.status_code == 422 and "Upload other.csv again" in missing.text


@pytest.mark.parametrize(
    ("files", "message"),
    [
        ([{"name": "main.py", "content": "x"}], "the program's own"),
        ([{"name": "Main.java", "content": "x"}], "the program's own"),
        ([{"name": "run_sql.py", "content": "x"}], "the program's own"),
        ([{"name": "a.csv", "content": "x"}, {"name": "a.csv", "content": "y"}], "same name"),
        ([{"name": "../etc/passwd", "content": "x"}], "pattern"),
        ([{"name": f"f{n}.csv", "content": "x"} for n in range(6)], "at most 5"),
    ],
)
def test_data_files_that_cant_be_used(as_teacher, files, message):
    response = as_teacher.post("/api/problems", json=ml_body(files=files))
    assert response.status_code == 422 and message in response.text


def test_changing_the_data_or_checker_checks_every_version_again(as_teacher, sqlite_db, ml_problem):
    version = {
        "title": "Correlation of the first five",
        "statement": "Print the correlation for the first five rows of marks.csv.",
        "solution": FIT.replace("pd.read_csv('marks.csv')", "pd.read_csv('marks.csv').head(5)"),
        "solution_language": "python",
        "tests": ml_body()["tests"],
    }
    path = f"/api/problems/{ml_problem['id']}"
    assert as_teacher.post(f"{path}/variants", json=version).status_code == 201

    def checks() -> int:
        kind = SubmissionKind.solution_check
        return len(sqlite_db.scalars(select(Submission).where(Submission.kind == kind)).all())

    before = checks()
    as_teacher.put(path, json=ml_body(statement="Print the correlation, to three places."))
    assert checks() == before + 1  # the original only
    as_teacher.put(path, json=ml_body(tolerance=0.02))
    assert checks() == before + 3  # the original and its version
    as_teacher.put(path, json=ml_body(tolerance=0.02, files=[{"name": "marks.csv"}]))
    assert checks() == before + 4  # unchanged file: the original only


def test_filling_outputs_uses_the_files_in_the_form(as_teacher, ml_problem):
    from app.api.health import get_sandbox
    from app.main import app

    sandbox = FakeSandbox(lambda stdin: ran("0.998\n"))
    app.dependency_overrides[get_sandbox] = lambda: sandbox
    body = {
        "solution": FIT,
        "solution_language": "python",
        "inputs": [""],
        "problem_id": ml_problem["id"],
        "files": [{"name": "marks.csv"}, {"name": "extra.csv", "content": "x\n"}],
    }
    try:
        filled = as_teacher.post("/api/problems/outputs", json=body)
    finally:
        app.dependency_overrides.pop(get_sandbox)
    assert filled.json()["outputs"][0]["output"] == "0.998\n"
    assert sandbox.calls[0]["files"] == {"marks.csv": MARKS, "extra.csv": "x\n"}


def test_versions_of_a_problem_with_data_take_outputs_from_their_solution(sqlite_db, variant):
    variant.problem.files = [DataFile(name="marks.csv", content=MARKS)]
    sqlite_db.commit()
    sandbox = FakeSandbox(lambda stdin: ran(f"{len(stdin)}\n"))
    llm = FakeLLM(answer())

    variants.generate(sqlite_db, variant.problem_id, sandbox, llm)

    new = variant.problem.variants[-1]
    # The model's own expected outputs are replaced by what the solution printed
    assert [test.expected_output for test in new.tests] == [
        f"{len(test.input)}\n" for test in new.tests
    ]
    assert sandbox.calls[0]["files"] == {"marks.csv": MARKS}
    assert "marks.csv, first lines:\nhours,marks" in llm.prompts[0]
    # The instructions are the data ones: libraries allowed, outputs from the solution
    assert "numpy, pandas and scikit-learn" in llm.systems[0]


def test_a_version_whose_solution_fails_on_the_data_is_rejected(sqlite_db, variant):
    variant.problem.files = [DataFile(name="marks.csv", content=MARKS)]
    sqlite_db.commit()
    crash = ran(status="Nonzero Exit Status", stderr="Traceback ...\nKeyError: 'score'\n")
    sandbox = FakeSandbox(lambda stdin: crash)

    with pytest.raises(variants.JobFailed, match="failed on test 1: KeyError: 'score'"):
        variants.generate(sqlite_db, variant.problem_id, sandbox, FakeLLM(*[answer()] * 3))


def test_students_see_the_files_and_how_answers_are_compared(
    sqlite_db, live, simran, exam_path, pool_problem
):
    pool_problem.files = [DataFile(name="marks.csv", content=MARKS)]
    pool_problem.checker, pool_problem.tolerance = "close", 0.01
    sqlite_db.commit()

    question = simran.get(exam_path).json()["answers"][0]["question"]

    assert (question["checker"], question["tolerance"]) == ("close", 0.01)
    assert [(f["name"], f["lines"]) for f in question["files"]] == [("marks.csv", 8)]
    assert question["files"][0]["preview"].startswith("hours,marks\n1,40")
