import re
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

    def run_tests(
        self, language, source, inputs, *, time_limit_ms, memory_limit_mb, files=None
    ) -> Batch:
        self.calls.append(
            {
                "language": language,
                "source": source,
                "inputs": list(inputs),
                "time_limit_ms": time_limit_ms,
                "memory_limit_mb": memory_limit_mb,
                # Recorded only for a problem with data files
                **({"files": dict(files)} if files else {}),
            }
        )
        if self.error:
            raise self.error
        if self.compile_error:
            return Batch(compile_error=self.compile_error, runs=[])
        unpacked = re.match(
            r"\s*(\w+(?:\s*,\s*\w+)+)\s*=\s*map\(int, input\(\)\.split\(\)\)", source
        )
        names = len(unpacked.group(1).split(",")) if unpacked else None
        return Batch(
            compile_error=None,
            runs=[
                # Like Python, `a, b, c = map(...)` fails on a line with another count of values
                ran(status="Nonzero Exit Status", stderr="ValueError: not enough values")
                if self.program is adds and names and len(stdin.split()) != names
                else self.program(stdin)
                for stdin in inputs
            ],
        )


class FakeLLM:
    """Stands in for Ollama: hands out `answers` in order, raising any that are exceptions.
    Every prompt is recorded. Asked for variant ideas, it gives `ideas` (an exception is
    raised), without using up an answer; those prompts are kept apart in idea_prompts."""

    model = "fake-coder"

    def __init__(self, *answers, ideas=("Print the sum of three numbers",)) -> None:
        self.answers = list(answers)
        self.ideas = ideas
        self.prompts: list[str] = []
        self.systems: list[str] = []
        self.idea_prompts: list[str] = []

    def chat_json(self, system, user, schema, *, temperature=0.7):
        if schema.get("required") == ["ideas"]:
            self.idea_prompts.append(user)
            if isinstance(self.ideas, Exception):
                raise self.ideas
            return {"ideas": list(self.ideas)}
        self.prompts.append(user)
        self.systems.append(system)
        answer = self.answers.pop(0)
        if isinstance(answer, Exception):
            raise answer
        return answer

    def status(self) -> str:
        return "ok"


THREE = "a, b, c = map(int, input().split())\nprint(a + b + c)\n"


def cases(numbers: list[tuple[int, ...]]) -> list[dict]:
    return [
        {"input": " ".join(map(str, row)), "expected_output": f"{sum(row)}\n"} for row in numbers
    ]


def variant_answer(**changes) -> dict:
    """Sum of three numbers: fine as a variant of A + B, and FakeSandbox's program adds up any
    numbers it gets, so the solution passes these tests."""
    return {
        "title": "Sum of three",
        "statement": "Three integers x, y and z are given on one line, each between -1000 and "
        "1000. Output their total.",
        "solution": THREE,
        "check": "print(sum(map(int, input().split())))\n",
        "tests": cases(
            [
                (1, 2, 3),
                (0, 0, 0),
                (-1, -2, -3),
                (5, 5, 5),
                (9, -9, 1),
                (100, 200, 300),
                (7, 8, 9),
                (-1000, 1000, 0),
            ]
        ),
        **changes,
    }


def viva_questions(**changes) -> dict:
    """What the model answers when asked for viva questions on an A + B program."""
    return {
        "explain": {
            "question": "Why do you call split() on the input line?",
            "answer": "Both numbers come on one line, so split() separates them before int().",
        },
        "modify": {
            "question": "How would you change your code to add three numbers instead?",
            "answer": "Unpack three values from the split line and add all three.",
        },
        "predict": {"question": "What does your program print for 7 8?", "input": "7 8"},
        **changes,
    }
