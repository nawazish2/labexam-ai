"""Exercise the load-test polling method without starting Locust or a server."""

import ast
from pathlib import Path
from types import SimpleNamespace

import pytest


@pytest.fixture
def poll():
    # The method has no Locust-specific behavior; isolate it from Locust's event-loop setup.
    path = Path(__file__).resolve().parents[2] / "loadtest" / "locustfile.py"
    tree = ast.parse(path.read_text())
    student = next(
        node for node in tree.body if isinstance(node, ast.ClassDef) and node.name == "Student"
    )
    method = next(
        node
        for node in student.body
        if isinstance(node, ast.FunctionDef) and node.name == "until_done"
    )
    events = []
    namespace = {
        "time": SimpleNamespace(time=lambda: 0),
        "RESULT_TIMEOUT": 180,
        "record_wait": lambda *args: events.append(args),
    }
    exec(compile(ast.Module(body=[method], type_ignores=[]), str(path), "exec"), namespace)
    return namespace["until_done"], events


@pytest.mark.parametrize(
    "result",
    [
        {"status": "failed", "passed": None, "total": None},
        {"status": "compile_error", "passed": 0, "total": 4},
        {"status": "graded", "passed": None, "total": None},
        {"status": "graded", "passed": 0, "total": 0},
    ],
)
def test_load_test_reports_incomplete_grading_as_failure(poll, result):
    until_done, events = poll
    student = SimpleNamespace(
        environment=object(),
        wait=lambda _: None,
        client=SimpleNamespace(
            get=lambda *a, **kw: SimpleNamespace(json=lambda: {"result": result})
        ),
    )

    assert until_done(student, "/result", "poll", "graded answer", 0) is None
    assert len(events) == 1
    assert isinstance(events[0][3], AssertionError)


def test_load_test_records_successful_grading(poll):
    until_done, events = poll
    result = {"status": "graded", "passed": 4, "total": 4}
    student = SimpleNamespace(
        environment=object(),
        wait=lambda _: None,
        client=SimpleNamespace(get=lambda *a, **kw: SimpleNamespace(json=lambda: result)),
    )

    assert until_done(student, "/result", "poll", "practice run", 0) == result
    assert len(events) == 1 and events[0][3] is None
