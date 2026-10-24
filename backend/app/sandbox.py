"""Client for the code sandbox (go-judge, see sandbox/README.md).

Student code never runs inside the backend. Every compile and run goes to the sandbox
container, which gives each program its own namespace with no network, and enforces CPU time,
wall time, memory and process limits.

Run `uv run python -m app.sandbox` to check that C, C++ and Python programs come back.
"""

import sys
from dataclasses import dataclass

import httpx

from app.config import get_settings

MIB = 1024 * 1024
MS = 1_000_000  # go-judge takes times in nanoseconds
OUTPUT_LIMIT = 64 * 1024
COMPILE_TIME_LIMIT_MS = 10_000
COMPILE_MEMORY_LIMIT_MB = 512
PROCESS_LIMIT = 50
ENV = ["PATH=/usr/bin:/bin"]


@dataclass(frozen=True)
class Language:
    source_file: str
    run_args: list[str]
    compile_args: list[str] | None = None
    binary: str | None = None


LANGUAGES: dict[str, Language] = {
    "c": Language(
        source_file="main.c",
        compile_args=["/usr/bin/gcc", "-O2", "-std=c17", "-o", "main", "main.c", "-lm"],
        binary="main",
        run_args=["main"],
    ),
    "cpp": Language(
        source_file="main.cpp",
        compile_args=["/usr/bin/g++", "-O2", "-std=c++17", "-o", "main", "main.cpp"],
        binary="main",
        run_args=["main"],
    ),
    "python": Language(source_file="main.py", run_args=["/usr/bin/python3", "main.py"]),
}


@dataclass(frozen=True)
class RunResult:
    """One run of a program. `status` is go-judge's ("Accepted", "Time Limit Exceeded",
    "Memory Limit Exceeded", "Nonzero Exit Status", "Signalled", ...) or "Compile Error"."""

    status: str
    stdout: str
    stderr: str
    exit_status: int
    time_ms: int
    memory_kb: int

    @property
    def ok(self) -> bool:
        return self.status == "Accepted"


class SandboxError(Exception):
    """The sandbox itself failed or could not be reached; the student's code is not to blame."""


class SandboxClient:
    def __init__(
        self,
        base_url: str | None = None,
        *,
        transport: httpx.BaseTransport | None = None,
        timeout: float = 60,
    ) -> None:
        self._http = httpx.Client(
            base_url=base_url or get_settings().sandbox_url, transport=transport, timeout=timeout
        )

    def version(self) -> str:
        response = self._http.get("/version", timeout=2)
        response.raise_for_status()
        return response.json()["buildVersion"]

    def run(
        self,
        language: str,
        source: str,
        stdin: str = "",
        *,
        time_limit_ms: int = 2000,
        memory_limit_mb: int = 256,
    ) -> RunResult:
        lang = LANGUAGES[language]
        copy_in: dict[str, dict[str, str]] = {lang.source_file: {"content": source}}
        cached: list[str] = []
        try:
            if lang.compile_args:
                compiled = self._exec(
                    lang.compile_args,
                    stdin="",
                    copy_in=copy_in,
                    time_limit_ms=COMPILE_TIME_LIMIT_MS,
                    memory_limit_mb=COMPILE_MEMORY_LIMIT_MB,
                    copy_out_cached=[lang.binary],
                )
                if compiled["status"] != "Accepted":
                    return _result(compiled, status="Compile Error")
                file_id = compiled["fileIds"][lang.binary]
                cached.append(file_id)
                copy_in = {lang.binary: {"fileId": file_id}}
            ran = self._exec(
                lang.run_args,
                stdin=stdin,
                copy_in=copy_in,
                time_limit_ms=time_limit_ms,
                memory_limit_mb=memory_limit_mb,
            )
            return _result(ran)
        finally:
            for file_id in cached:
                self._http.delete(f"/file/{file_id}")

    def _exec(
        self,
        args: list[str],
        *,
        stdin: str,
        copy_in: dict[str, dict[str, str]],
        time_limit_ms: int,
        memory_limit_mb: int,
        copy_out_cached: list[str] | None = None,
    ) -> dict:
        cmd = {
            "args": args,
            "env": ENV,
            "files": [
                {"content": stdin},
                {"name": "stdout", "max": OUTPUT_LIMIT},
                {"name": "stderr", "max": OUTPUT_LIMIT},
            ],
            "cpuLimit": time_limit_ms * MS,
            # Wall-clock limit catches programs that sleep or wait for input that never comes
            "clockLimit": 3 * time_limit_ms * MS,
            "memoryLimit": memory_limit_mb * MIB,
            "procLimit": PROCESS_LIMIT,
            "copyIn": copy_in,
            "copyOut": ["stdout", "stderr"],
        }
        if copy_out_cached:
            cmd["copyOutCached"] = copy_out_cached
        try:
            response = self._http.post("/run", json={"cmd": [cmd]})
            response.raise_for_status()
        except httpx.HTTPError as exc:
            raise SandboxError(f"sandbox request failed: {exc}") from exc
        result = response.json()[0]
        if result["status"] in ("Internal Error", "File Error"):
            raise SandboxError(f"{result['status']}: {result.get('error', '')}")
        return result


def _result(raw: dict, status: str | None = None) -> RunResult:
    files = raw.get("files", {})
    return RunResult(
        status=status or raw["status"],
        stdout=files.get("stdout", ""),
        stderr=files.get("stderr", ""),
        exit_status=raw.get("exitStatus", 0),
        time_ms=raw.get("time", 0) // MS,
        memory_kb=raw.get("memory", 0) // 1024,
    )


HELLO = {
    "c": '#include <stdio.h>\nint main(void) { int a, b; scanf("%d %d", &a, &b); '
    'printf("%d\\n", a + b); return 0; }\n',
    "cpp": "#include <iostream>\nint main() { int a, b; std::cin >> a >> b; "
    'std::cout << a + b << "\\n"; }\n',
    "python": "a, b = map(int, input().split())\nprint(a + b)\n",
}


def main() -> int:
    client = SandboxClient()
    print(f"go-judge {client.version()} at {get_settings().sandbox_url}")
    failed = False
    for language, source in HELLO.items():
        result = client.run(language, source, stdin="2 3\n")
        passed = result.ok and result.stdout.strip() == "5"
        failed |= not passed
        print(
            f"{language:>6}: {'ok' if passed else 'FAILED'} "
            f"({result.status}, {result.time_ms} ms, {result.memory_kb} KB) {result.stderr.strip()}"
        )
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
