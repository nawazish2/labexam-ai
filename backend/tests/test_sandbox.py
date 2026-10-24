import json

import httpx
import pytest

from app.sandbox import SandboxClient, SandboxError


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
