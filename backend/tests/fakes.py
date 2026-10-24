from collections.abc import Callable

from app.sandbox import Batch, RunResult


def ran(stdout: str = "", status: str = "Accepted", stderr: str = "") -> RunResult:
    return RunResult(
        status=status, stdout=stdout, stderr=stderr, exit_status=0, time_ms=4, memory_kb=2048
    )


def adds(stdin: str) -> RunResult:
    """A correct A + B program."""
    return ran(f"{sum(map(int, stdin.split()))}\n")


class FakeSandbox:
    """Stands in for go-judge: `program` turns each input into a run, unless the code
    doesn't compile. Every call is recorded."""

    def __init__(
        self,
        program: Callable[[str], RunResult] = adds,
        compile_error: RunResult | None = None,
        error: Exception | None = None,
    ) -> None:
        self.program = program
        self.compile_error = compile_error
        self.error = error
        self.calls: list[dict] = []

    def run_tests(self, language, source, inputs, *, time_limit_ms, memory_limit_mb) -> Batch:
        self.calls.append(
            {
                "language": language,
                "source": source,
                "inputs": list(inputs),
                "time_limit_ms": time_limit_ms,
                "memory_limit_mb": memory_limit_mb,
            }
        )
        if self.error:
            raise self.error
        if self.compile_error:
            return Batch(compile_error=self.compile_error, runs=[])
        return Batch(compile_error=None, runs=[self.program(stdin) for stdin in inputs])
