"""Client for the code sandbox (go-judge, see sandbox/README.md).

Student code never runs inside the backend. Every compile and run goes to the sandbox
container, which gives each program its own namespace with no network, and enforces CPU time,
wall time, memory and process limits.

Run `uv run python -m app.sandbox` to check that C, C++, Java, Python and SQL programs come
back, and that the ML labs' numpy, pandas and scikit-learn load.
"""

import re
import sys
from collections.abc import Mapping, Sequence
from contextlib import suppress
from dataclasses import dataclass, replace
from pathlib import Path

import httpx

from app.config import get_settings

MIB = 1024 * 1024
MS = 1_000_000  # go-judge takes times in nanoseconds
OUTPUT_LIMIT = 64 * 1024
COMPILE_TIME_LIMIT_MS = 10_000
COMPILE_MEMORY_LIMIT_MB = 512
PROCESS_LIMIT = 50
# One thread each for numpy's maths libraries: otherwise they start a thread per core, which
# can pass the process limit on a big server and makes run times jumpy
ENV = [
    "PATH=/usr/bin:/bin",
    "LANG=C.UTF-8",
    "OPENBLAS_NUM_THREADS=1",
    "OMP_NUM_THREADS=1",
    "MKL_NUM_THREADS=1",
    # scikit-learn runs in one process: the sandbox has no shared memory for joblib workers
    "JOBLIB_MULTIPROCESSING=0",
]

# Serial GC and the C1 compiler only: fewer threads and a faster start, which is what short
# lab programs need. -XX:-UsePerfData stops the JVM writing to /tmp.
JVM_FLAGS = ["-XX:+UseSerialGC", "-XX:TieredStopAtLevel=1", "-XX:-UsePerfData"]
JAVAC_FLAGS = " ".join(f"-J{flag}" for flag in [*JVM_FLAGS, "-Xmx256m"])


@dataclass(frozen=True)
class Language:
    source_file: str
    run_args: list[str]
    compile_args: list[str] | None = None
    binary: str | None = None
    # The JVM needs memory, threads and start-up time on top of what the student's code uses
    extra_memory_mb: int = 0
    time_factor: float = 1
    process_limit: int = PROCESS_LIMIT
    # Text in stderr that means the program ran out of memory inside its own runtime
    out_of_memory: str | None = None
    # Files the run needs next to the student's own, by name
    support_files: tuple[tuple[str, str], ...] = ()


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
    "java": Language(
        # {file}, {main} and {memory} are filled in per submission, see java_names()
        source_file="{file}.java",
        # javac writes one .class file per class, so pack them into a jar to cache one file.
        # jar's temp file must sit next to the jar: moving it across mounts is blocked.
        compile_args=[
            "/bin/sh",
            "-c",
            f"javac {JAVAC_FLAGS} -d classes {{file}}.java && "
            f"jar {JAVAC_FLAGS} -J-Djava.io.tmpdir=. cf main.jar -C classes .",
        ],
        binary="main.jar",
        run_args=[
            "/usr/bin/java",
            "-Xmx{memory}m",
            "-Xss64m",
            *JVM_FLAGS,
            "-cp",
            "main.jar",
            "{main}",
        ],
        extra_memory_mb=64,
        time_factor=2,
        process_limit=64,
        out_of_memory="java.lang.OutOfMemoryError: Java heap space",
    ),
    "python": Language(source_file="main.py", run_args=["/usr/bin/python3", "main.py"]),
    # DBMS labs: the query runs on a fresh SQLite database that each test's input creates
    "sql": Language(
        source_file="main.sql",
        run_args=["/usr/bin/python3", "-I", "run_sql.py"],
        support_files=(("run_sql.py", (Path(__file__).parent / "sql_runner.py").read_text()),),
    ),
}

# Comments, strings and char literals, removed before looking for class names and braces
_JAVA_NOISE = re.compile(
    r'"""[\s\S]*?"""'
    r'|"(?:\\.|[^"\\\n])*"'
    r"|'(?:\\.|[^'\\\n])*'"
    r"|//[^\n]*|/\*[\s\S]*?\*/"
)
_JAVA_TOKENS = re.compile(
    r"[{}]|\b(?:class|interface|enum|record)\s+(\w+)|\bstatic\s+(?:final\s+)?void\s+main\s*\("
)
_JAVA_PUBLIC = re.compile(
    r"\bpublic\s+(?:(?:final|abstract|sealed|non-sealed|strictfp)\s+)*"
    r"(?:class|interface|enum|record)\s+(\w+)"
)
_JAVA_PACKAGE = re.compile(r"^\s*package\s+([\w.]+)\s*;", re.MULTILINE)


def java_names(source: str) -> dict[str, str]:
    """Pick the file name and main class for a Java submission, so students can name their
    class anything. The file is named after the public class (javac requires it), and the
    program starts from the top-level class that declares main()."""
    code = _JAVA_NOISE.sub(" ", source)
    public = _JAVA_PUBLIC.search(code)
    depth, top_level, main = 0, None, None
    for token in _JAVA_TOKENS.finditer(code):
        if token[0] == "{":
            depth += 1
        elif token[0] == "}":
            depth -= 1
        elif token[1]:
            if depth == 0:
                top_level = token[1]
        elif top_level:
            main = top_level
            break
    file = public[1] if public else main or "Main"
    main = main or file
    package = _JAVA_PACKAGE.search(code)
    return {"file": file, "main": f"{package[1]}.{main}" if package else main}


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


@dataclass(frozen=True)
class Batch:
    """A program run on several inputs. If it didn't compile, `compile_error` says why and
    `runs` is empty; otherwise there is one run per input, in order."""

    compile_error: RunResult | None
    runs: list[RunResult]


class SandboxError(Exception):
    """The sandbox itself failed or could not be reached; the student's code is not to blame."""


class SandboxDown(SandboxError):
    """The sandbox can't be reached at all (stopped, or restarting): wait for it, however long
    it takes, since nothing about the job itself is wrong."""


# Errors that mean nobody answered, or the sandbox went away in the middle of an answer
UNREACHABLE = (httpx.ConnectError, httpx.ConnectTimeout, httpx.RemoteProtocolError)


def failed(what: str, exc: httpx.HTTPError) -> SandboxError:
    kind = SandboxDown if isinstance(exc, UNREACHABLE) else SandboxError
    return kind(f"sandbox {what} failed: {exc}")


class SandboxClient:
    def __init__(
        self,
        base_url: str | None = None,
        *,
        transport: httpx.BaseTransport | None = None,
        timeout: float = 60,
    ) -> None:
        self._timeout = timeout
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
        """Compile and run a program once. A compile error comes back as a "Compile Error"
        result."""
        batch = self.run_tests(
            language,
            source,
            [stdin],
            time_limit_ms=time_limit_ms,
            memory_limit_mb=memory_limit_mb,
        )
        return batch.compile_error or batch.runs[0]

    def run_tests(
        self,
        language: str,
        source: str,
        inputs: Sequence[str],
        *,
        time_limit_ms: int = 2000,
        memory_limit_mb: int = 256,
        files: Mapping[str, str] | None = None,
    ) -> Batch:
        """Compile once, then run the program on each input in turn. `files` are the
        problem's data files, by name, next to the program on every run."""
        lang = _prepare(LANGUAGES[language], source, memory_limit_mb)
        copy_in: dict[str, dict[str, str]] = {lang.source_file: {"content": source}}
        copy_in |= {name: {"content": content} for name, content in lang.support_files}
        cached: list[str] = []
        try:
            # Sent to the sandbox once and reused by every run, not once per test
            data: dict[str, dict[str, str]] = {}
            for name, content in (files or {}).items():
                data[name] = {"fileId": self._upload(name, content)}
                cached.append(data[name]["fileId"])
            copy_in |= data
            if lang.compile_args:
                compiled = self._exec(
                    lang.compile_args,
                    stdin="",
                    copy_in=copy_in,
                    time_limit_ms=COMPILE_TIME_LIMIT_MS,
                    memory_limit_mb=COMPILE_MEMORY_LIMIT_MB,
                    process_limit=lang.process_limit,
                    copy_out_cached=[lang.binary],
                )
                if compiled["status"] != "Accepted":
                    return Batch(compile_error=_result(compiled, status="Compile Error"), runs=[])
                file_id = compiled["fileIds"][lang.binary]
                cached.append(file_id)
                copy_in = {lang.binary: {"fileId": file_id}, **data}
            runs = []
            for stdin in inputs:
                ran = self._exec(
                    lang.run_args,
                    stdin=stdin,
                    copy_in=copy_in,
                    time_limit_ms=round(time_limit_ms * lang.time_factor),
                    memory_limit_mb=memory_limit_mb + lang.extra_memory_mb,
                    process_limit=lang.process_limit,
                )
                stderr = ran.get("files", {}).get("stderr", "")
                if lang.out_of_memory and lang.out_of_memory in stderr:
                    runs.append(_result(ran, status="Memory Limit Exceeded"))
                else:
                    runs.append(_result(ran))
            return Batch(compile_error=None, runs=runs)
        finally:
            for file_id in cached:
                # Cache cleanup must not discard a result or mask the execution error.
                with suppress(httpx.HTTPError):
                    self._http.delete(f"/file/{file_id}")

    def _upload(self, name: str, content: str) -> str:
        try:
            response = self._http.post("/file", files={"file": (name, content.encode())})
            response.raise_for_status()
        except httpx.HTTPError as exc:
            raise failed("upload", exc) from exc
        return response.json()

    def _exec(
        self,
        args: list[str],
        *,
        stdin: str,
        copy_in: dict[str, dict[str, str]],
        time_limit_ms: int,
        memory_limit_mb: int,
        process_limit: int,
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
            "procLimit": process_limit,
            "copyIn": copy_in,
            "copyOut": ["stdout", "stderr"],
        }
        if copy_out_cached:
            cmd["copyOutCached"] = copy_out_cached
        try:
            # Longer than the run may take by the wall clock, so a program that hangs comes
            # back as "Time Limit Exceeded" rather than as a sandbox that didn't answer
            wait = max(self._timeout, 3 * time_limit_ms / 1000 + 15)
            response = self._http.post("/run", json={"cmd": [cmd]}, timeout=wait)
            response.raise_for_status()
        except httpx.HTTPError as exc:
            raise failed("request", exc) from exc
        result = response.json()[0]
        if result["status"] in ("Internal Error", "File Error"):
            raise SandboxError(f"{result['status']}: {result.get('error', '')}")
        return result


def _prepare(lang: Language, source: str, memory_limit_mb: int) -> Language:
    if "{" not in lang.source_file:
        return lang
    values = {**java_names(source), "memory": memory_limit_mb}

    def fill(args: list[str]) -> list[str]:
        return [arg.format(**values) for arg in args]

    return replace(
        lang,
        source_file=lang.source_file.format(**values),
        compile_args=fill(lang.compile_args or []),
        run_args=fill(lang.run_args),
    )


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
    "java": "import java.util.Scanner;\n\npublic class Main {\n"
    "    public static void main(String[] args) {\n"
    "        Scanner in = new Scanner(System.in);\n"
    "        System.out.println(in.nextInt() + in.nextInt());\n    }\n}\n",
    "python": "a, b = map(int, input().split())\nprint(a + b)\n",
    "sql": "SELECT a + b FROM t;\n",
}
ML_CHECK = (
    "import numpy, pandas, sklearn.linear_model\n"
    "row = pandas.read_csv('data.csv').iloc[0]\n"
    "print(int(numpy.sum(row)))\n"
)
# SQL reads no numbers: its input is the database, so it gets a table of its own
HELLO_INPUT = {"sql": "CREATE TABLE t (a INT, b INT);\nINSERT INTO t VALUES (2, 3);\n"}


def main() -> int:
    client = SandboxClient()
    print(f"go-judge {client.version()} at {get_settings().sandbox_url}")
    failed = False
    for language, source in HELLO.items():
        result = client.run(language, source, stdin=HELLO_INPUT.get(language, "2 3\n"))
        passed = result.ok and result.stdout.strip() == "5"
        failed |= not passed
        print(
            f"{language:>6}: {'ok' if passed else 'FAILED'} "
            f"({result.status}, {result.time_ms} ms, {result.memory_kb} KB) {result.stderr.strip()}"
        )
    # The ML labs' libraries, and a data file next to the program
    result = client.run_tests(
        "python",
        ML_CHECK,
        [""],
        time_limit_ms=10_000,
        memory_limit_mb=512,
        files={"data.csv": "a,b\n2,3\n"},
    ).runs[0]
    passed = result.ok and result.stdout.strip() == "5"
    failed |= not passed
    print(
        f"    ml: {'ok' if passed else 'FAILED'} "
        f"({result.status}, {result.time_ms} ms, {result.memory_kb} KB) {result.stderr.strip()}"
    )
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
