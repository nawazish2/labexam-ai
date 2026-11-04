import json

import httpx
import pytest

from app.sandbox import SandboxClient, SandboxDown, SandboxError, java_names


def fake_go_judge(responses: list[dict], seen: list[dict], deleted: list[str]):
    """A stand-in for go-judge that returns `responses` in order and records each request."""

    def handler(request: httpx.Request) -> httpx.Response:
        if request.method == "DELETE":
            deleted.append(request.url.path.removeprefix("/file/"))
            return httpx.Response(200, json=None)
        seen.append(json.loads(request.content))
        return httpx.Response(200, json=[responses.pop(0)])

    return httpx.MockTransport(handler)


def accepted(stdout: str = "", **extra) -> dict:
    return {
        "status": "Accepted",
        "exitStatus": 0,
        "time": 3_000_000,
        "memory": 2_097_152,
        "files": {"stdout": stdout, "stderr": ""},
        **extra,
    }


def test_python_runs_in_one_request_with_limits():
    seen, deleted = [], []
    client = SandboxClient(
        "http://sandbox", transport=fake_go_judge([accepted("5\n")], seen, deleted)
    )

    result = client.run(
        "python", "print(5)", stdin="2 3\n", time_limit_ms=1000, memory_limit_mb=128
    )

    assert result.ok and result.stdout == "5\n"
    assert (result.time_ms, result.memory_kb) == (3, 2048)
    cmd = seen[0]["cmd"][0]
    assert cmd["args"] == ["/usr/bin/python3", "main.py"]
    assert cmd["files"][0] == {"content": "2 3\n"}
    assert cmd["cpuLimit"] == 1_000_000_000
    assert cmd["clockLimit"] == 3_000_000_000
    assert cmd["memoryLimit"] == 128 * 1024 * 1024
    assert deleted == []


def test_c_compiles_then_runs_the_cached_binary_and_cleans_up():
    seen, deleted = [], []
    responses = [accepted(fileIds={"main": "BIN123"}), accepted("5\n")]
    client = SandboxClient("http://sandbox", transport=fake_go_judge(responses, seen, deleted))

    result = client.run("c", "int main(){}", stdin="2 3\n")

    assert result.ok
    compile_cmd, run_cmd = seen[0]["cmd"][0], seen[1]["cmd"][0]
    assert compile_cmd["args"][0] == "/usr/bin/gcc"
    assert compile_cmd["copyOutCached"] == ["main"]
    assert run_cmd["copyIn"] == {"main": {"fileId": "BIN123"}}
    assert deleted == ["BIN123"]


def test_compile_error_returns_compiler_output_and_skips_the_run():
    seen, deleted = [], []
    failed = {
        "status": "Nonzero Exit Status",
        "exitStatus": 1,
        "files": {"stdout": "", "stderr": "main.c:1: error: expected ')'"},
    }
    client = SandboxClient("http://sandbox", transport=fake_go_judge([failed], seen, deleted))

    result = client.run("c", "int main( {}")

    assert result.status == "Compile Error"
    assert "expected ')'" in result.stderr
    assert len(seen) == 1


def test_internal_error_raises_sandbox_error():
    seen, deleted = [], []
    broken = {"status": "Internal Error", "error": "cgroup missing"}
    client = SandboxClient("http://sandbox", transport=fake_go_judge([broken], seen, deleted))

    with pytest.raises(SandboxError, match="cgroup missing"):
        client.run("python", "print(1)")


@pytest.mark.parametrize(
    ("source", "file", "main"),
    [
        ("public class Main { public static void main(String[] a) {} }", "Main", "Main"),
        # No public class: the class with main() names both the file and the program
        (
            "class Helper {}\nclass Factorial { public static void main(String[] a) {} }",
            "Factorial",
            "Factorial",
        ),
        # A public class without main(), and braces and keywords hidden in strings and comments
        (
            "public class Stack {}\n// class Fake {\nclass Main { static void main(String[] a) "
            "{ String s = \"} class X {\"; char c = '{'; } }",
            "Stack",
            "Main",
        ),
        (
            "package lab;\npublic final class Solution {\n  static class Node {}\n"
            "  public static void main(String... a) {}\n}",
            "Solution",
            "lab.Solution",
        ),
        ("", "Main", "Main"),
    ],
)
def test_java_names_follow_the_students_class(source, file, main):
    assert java_names(source) == {"file": file, "main": main}


def test_java_compiles_to_a_jar_and_gets_jvm_headroom():
    seen, deleted = [], []
    responses = [accepted(fileIds={"main.jar": "JAR1"}), accepted("3628800\n")]
    client = SandboxClient("http://sandbox", transport=fake_go_judge(responses, seen, deleted))
    source = "class Factorial { public static void main(String[] a) {} }"

    result = client.run("java", source, time_limit_ms=1000, memory_limit_mb=128)

    assert result.ok
    compile_cmd, run_cmd = seen[0]["cmd"][0], seen[1]["cmd"][0]
    assert list(compile_cmd["copyIn"]) == ["Factorial.java"]
    assert "javac" in compile_cmd["args"][2] and "Factorial.java" in compile_cmd["args"][2]
    assert compile_cmd["copyOutCached"] == ["main.jar"]
    assert run_cmd["args"][0] == "/usr/bin/java" and run_cmd["args"][-1] == "Factorial"
    assert "-Xmx128m" in run_cmd["args"]
    assert run_cmd["memoryLimit"] == (128 + 64) * 1024 * 1024
    assert run_cmd["cpuLimit"] == 2_000_000_000
    assert deleted == ["JAR1"]


def test_java_heap_exhaustion_is_a_memory_limit():
    seen, deleted = [], []
    oom = {
        "status": "Nonzero Exit Status",
        "exitStatus": 1,
        "files": {"stdout": "", "stderr": "java.lang.OutOfMemoryError: Java heap space"},
    }
    responses = [accepted(fileIds={"main.jar": "JAR1"}), oom]
    client = SandboxClient("http://sandbox", transport=fake_go_judge(responses, seen, deleted))

    result = client.run("java", "public class Main {}")

    assert result.status == "Memory Limit Exceeded"


def test_tests_compile_once_and_run_once_per_input():
    seen, deleted = [], []
    responses = [accepted(fileIds={"main": "BIN1"}), accepted("5\n"), accepted("30\n")]
    client = SandboxClient("http://sandbox", transport=fake_go_judge(responses, seen, deleted))

    batch = client.run_tests("cpp", "int main(){}", ["2 3\n", "10 20\n"], time_limit_ms=500)

    assert batch.compile_error is None
    assert [run.stdout for run in batch.runs] == ["5\n", "30\n"]
    assert len(seen) == 3
    assert [request["cmd"][0]["files"][0] for request in seen[1:]] == [
        {"content": "2 3\n"},
        {"content": "10 20\n"},
    ]
    assert all(request["cmd"][0]["cpuLimit"] == 500_000_000 for request in seen[1:])
    assert deleted == ["BIN1"]


def test_tests_that_dont_compile_are_not_run():
    seen, deleted = [], []
    failed = {
        "status": "Nonzero Exit Status",
        "exitStatus": 1,
        "files": {"stdout": "", "stderr": "error: expected ';'"},
    }
    client = SandboxClient("http://sandbox", transport=fake_go_judge([failed], seen, deleted))

    batch = client.run_tests("cpp", "int main() { return 0 }", ["1\n", "2\n"])

    assert batch.compile_error.status == "Compile Error"
    assert batch.runs == []
    assert len(seen) == 1


def test_the_compiled_program_is_deleted_even_if_a_run_fails():
    seen, deleted = [], []
    broken = {"status": "Internal Error", "error": "out of disk"}
    responses = [accepted(fileIds={"main": "BIN1"}), accepted("5\n"), broken]
    client = SandboxClient("http://sandbox", transport=fake_go_judge(responses, seen, deleted))

    with pytest.raises(SandboxError, match="out of disk"):
        client.run_tests("c", "int main(){}", ["1\n", "2\n", "3\n"])

    assert deleted == ["BIN1"]


@pytest.mark.parametrize("execution_fails", [False, True])
def test_cache_cleanup_connection_error_does_not_replace_execution_result(execution_fails):
    requests = 0

    def handler(request):
        nonlocal requests
        if request.method == "DELETE":
            raise httpx.ConnectError("cleanup failed", request=request)
        requests += 1
        if requests == 1:
            return httpx.Response(200, json=[accepted(fileIds={"main": "BIN1"})])
        if execution_fails:
            raise httpx.ReadTimeout("execution timed out", request=request)
        return httpx.Response(200, json=[accepted("5\n")])

    client = SandboxClient("http://sandbox", transport=httpx.MockTransport(handler))
    if execution_fails:
        with pytest.raises(SandboxError, match="execution timed out"):
            client.run("c", "int main(){}")
    else:
        result = client.run("c", "int main(){}")
        assert result.ok and result.stdout == "5\n"


def test_sql_runs_the_runner_with_the_query_and_the_database_on_stdin():
    seen, deleted = [], []
    client = SandboxClient(
        "http://sandbox", transport=fake_go_judge([accepted("5\n")], seen, deleted)
    )

    client.run("sql", "SELECT a + b FROM t;", stdin="CREATE TABLE t (a, b);")

    cmd = seen[0]["cmd"][0]
    assert cmd["args"] == ["/usr/bin/python3", "-I", "run_sql.py"]
    assert cmd["copyIn"]["main.sql"] == {"content": "SELECT a + b FROM t;"}
    assert "def run(setup: str, query: str)" in cmd["copyIn"]["run_sql.py"]["content"]
    assert cmd["files"][0] == {"content": "CREATE TABLE t (a, b);"}


@pytest.mark.parametrize(
    ("error", "down"),
    [
        (httpx.ConnectError("connection refused"), True),
        (httpx.RemoteProtocolError("server disconnected"), True),
        (httpx.ReadTimeout("no answer"), False),
    ],
)
def test_an_unreachable_sandbox_is_told_apart_from_a_failing_one(error, down):
    def handler(request):
        error.request = request
        raise error

    client = SandboxClient("http://sandbox", transport=httpx.MockTransport(handler))
    with pytest.raises(SandboxError) as raised:
        client.run("python", "print(1)")
    assert isinstance(raised.value, SandboxDown) is down
