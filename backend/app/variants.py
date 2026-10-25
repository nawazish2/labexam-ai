"""Problem variants. The LLM rewrites the teacher's problem into a new one that tests the same
idea at the same difficulty, with its own reference solution and tests. Each candidate is
checked before a teacher sees it, and thrown away if:

1. its statement is a near copy of the original or of another variant;
2. its solution is much longer or more complex than the teacher's: lizard's token count and
   cyclomatic complexity must each be within about 30%, so no seat gets a harder question;
3. its solution fails any of its own tests in the sandbox. The model writes the expected
   outputs itself, so the two have to agree.

After a rejection the model is told why and asked again, up to ATTEMPTS times per variant.
Every candidate, kept or not, is logged in variant_attempts. Kept variants still need the
teacher's approval before any student gets one. `python -m app.variant_check` tries it all.
"""

import textwrap
import time
from dataclasses import dataclass
from difflib import SequenceMatcher
from typing import Any

import lizard
from sqlalchemy.orm import Session

from app import grading
from app.jobs import JobFailed
from app.llm import LLMClient
from app.models import (
    Problem,
    SubmissionKind,
    TestCase,
    Variant,
    VariantAttempt,
    Verdict,
)
from app.sandbox import SandboxClient

ATTEMPTS = 3
SIZE_TOLERANCE = 0.3
# Short solutions vary a lot in relative terms, so always allow at least this much either way
MIN_TOKEN_SLACK = 20
MIN_COMPLEXITY_SLACK = 2
MAX_SIMILARITY = 0.85
TESTS = (8, 12)
FILE_NAMES = {"c": "main.c", "cpp": "main.cpp", "java": "Main.java", "python": "main.py"}
LANGUAGE_NAMES = {"c": "C", "cpp": "C++", "java": "Java", "python": "Python 3"}

SCHEMA = {
    "type": "object",
    "properties": {
        "title": {"type": "string"},
        "statement": {"type": "string"},
        "solution": {"type": "string"},
        "tests": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "input": {"type": "string"},
                    "expected_output": {"type": "string"},
                },
                "required": ["input", "expected_output"],
            },
        },
    },
    "required": ["title", "statement", "solution", "tests"],
}

SYSTEM = """You write variants of programming questions for college lab exams. A variant is \
a new question that tests the same programming idea at the same difficulty as the original, \
so it is fair to give it to the student in the next seat. It must also be different enough \
that a neighbour's answer doesn't help: change what has to be computed, not only the story \
or the names.

Rules:
- The program reads its input from standard input and prints only the answer: no prompts \
such as "Enter a number".
- The statement says exactly what the input and the output look like, with limits on every \
value, and keeps the input format as simple as the original's.
- The answer is exact: no floating point output, no ties left open, and never more than one \
correct output.
- The reference solution is in {language} and uses only the standard library.
- Write {tests} tests with small inputs that you can work out by hand, including edge cases. \
Each expected_output must be exactly what the reference solution prints for that input. The \
first {samples} are shown to students as examples; the rest stay hidden.

Answer with JSON only."""


@dataclass(frozen=True)
class Size:
    tokens: int
    complexity: int


@dataclass(frozen=True)
class Candidate:
    title: str
    statement: str
    solution: str
    tests: list[tuple[str, str]]


def measure(language: str, source: str) -> Size:
    """lizard's token count (which ignores formatting) and total cyclomatic complexity."""
    if language == "python":
        # lizard measures complexity only inside functions, and lab answers are often scripts
        source = "def solution():\n" + textwrap.indent(source, "    ")
    info = lizard.analyze_file.analyze_source_code(FILE_NAMES[language], source)
    complexity = sum(function.cyclomatic_complexity for function in info.function_list)
    return Size(tokens=info.token_count, complexity=max(complexity, 1))


def size_problem(base: Size, size: Size) -> str | None:
    for name, ours, theirs, slack in (
        ("length", base.tokens, size.tokens, MIN_TOKEN_SLACK),
        ("complexity", base.complexity, size.complexity, MIN_COMPLEXITY_SLACK),
    ):
        if abs(theirs - ours) > max(ours * SIZE_TOLERANCE, slack):
            return (
                f"its solution's {name} ({theirs}) is too far from the original's ({ours}), "
                "so it wouldn't be the same difficulty"
            )
    return None


def similarity(one: str, other: str) -> float:
    return SequenceMatcher(None, one.lower().split(), other.lower().split()).ratio()


def copy_problem(statement: str, variants: list[Variant]) -> str | None:
    for variant in variants:
        if similarity(statement, variant.statement) > MAX_SIMILARITY:
            return f"its statement is almost the same as V{variant.number}'s"
    return None


def parse(answer: Any) -> Candidate:
    """The model's answer as a candidate, or a ValueError saying what is wrong with it."""
    if not isinstance(answer, dict):
        raise ValueError("the answer wasn't a JSON object")
    fields = {}
    for field, limit in (("title", 200), ("statement", 20_000), ("solution", 100_000)):
        value = answer.get(field)
        if not isinstance(value, str) or not value.strip():
            raise ValueError(f"the answer had no {field}")
        if len(value) > limit:
            raise ValueError(f"the {field} was longer than {limit} characters")
        fields[field] = value.strip()
    tests = answer.get("tests")
    if not isinstance(tests, list) or not TESTS[0] <= len(tests) <= TESTS[1]:
        raise ValueError(f"the answer needs {TESTS[0]} to {TESTS[1]} tests")
    pairs = []
    for test in tests:
        given, expected = (
            test.get(key) if isinstance(test, dict) else None
            for key in ("input", "expected_output")
        )
        if not isinstance(given, str) or not isinstance(expected, str) or not expected.strip():
            raise ValueError("every test needs an input and an expected_output")
        if len(given) > 10_000 or len(expected) > 10_000:
            raise ValueError("a test was too big; tests should be small")
        pairs.append((given if given.endswith("\n") or not given else given + "\n", expected))
    if len({given for given, _ in pairs}) < len(pairs):
        raise ValueError("two tests had the same input")
    return Candidate(tests=pairs, **fields)


def shorten(text: str, limit: int = 80) -> str:
    text = " ".join(text.split())
    return text if len(text) <= limit else text[: limit - 3] + "..."


def test_problem(
    candidate: Candidate, language: str, problem: Problem, sandbox: SandboxClient
) -> str | None:
    batch = sandbox.run_tests(
        language,
        candidate.solution,
        [given for given, _ in candidate.tests],
        time_limit_ms=problem.time_limit_ms,
        memory_limit_mb=problem.memory_limit_mb,
    )
    if batch.compile_error:
        error = batch.compile_error.stderr or batch.compile_error.stdout
        return f"its solution didn't compile: {shorten(error, 200)}"
    for number, ((given, expected), run) in enumerate(
        zip(candidate.tests, batch.runs, strict=True), start=1
    ):
        result = grading.verdict(run, expected)
        if result == Verdict.wrong_answer:
            return (
                f"for test {number} (input {shorten(given)!r}) its solution printed "
                f"{shorten(run.stdout)!r} but the test expects {shorten(expected)!r}"
            )
        if result != Verdict.passed:
            return f"its solution hit a {result.replace('_', ' ')} on test {number}"
    return None


def first_sentence(text: str) -> str:
    return shorten(text.split(". ")[0], 120)


def prompt(problem: Problem, rejected_because: str | None) -> str:
    original = problem.original
    example = next((test for test in original.tests if test.sample), original.tests[0])
    lines = [
        f"Original question: {original.title or problem.title}",
        "",
        original.statement,
        "",
        f"Reference solution ({LANGUAGE_NAMES[original.solution_language]}):",
        original.solution,
        "",
        "One of its tests:",
        f"Input:\n{example.input}",
        f"Expected output:\n{example.expected_output}",
    ]
    others = [variant for variant in problem.variants if variant.number > 0]
    if others:
        lines += ["", "Variants that already exist; make yours different from every one:"]
        lines += [f"- {v.title}: {first_sentence(v.statement)}" for v in others]
    if rejected_because:
        lines += [
            "",
            f"Your last variant was rejected because {rejected_because}. Write a new one, and "
            "work out every expected output carefully.",
        ]
    return "\n".join(lines)


def generate(db: Session, problem_id: int, sandbox: SandboxClient, llm: LLMClient) -> None:
    """The worker's job: adds one checked variant to the problem, waiting for approval. An
    LLMError or SandboxError is left to the worker, which tries again later."""
    problem = db.get(Problem, problem_id)
    if problem is None:
        return  # deleted while the job waited
    original = problem.original
    language = original.solution_language
    base = measure(language, original.solution)
    samples = min(max(sum(test.sample for test in original.tests), 1), 3)
    system = SYSTEM.format(
        language=LANGUAGE_NAMES[language], tests=f"{TESTS[0]} to {TESTS[0] + 2}", samples=samples
    )
    reason = None
    for _ in range(ATTEMPTS):
        started = time.monotonic()
        size = None
        try:
            candidate = parse(llm.chat_json(system, prompt(problem, reason), SCHEMA))
            size = measure(language, candidate.solution)
            reason = (
                copy_problem(candidate.statement, problem.variants)
                or size_problem(base, size)
                or test_problem(candidate, language, problem, sandbox)
            )
        except ValueError as error:
            reason = str(error)
        attempt = VariantAttempt(
            problem_id=problem.id,
            accepted=False,
            reason=reason,
            tokens=size.tokens if size else None,
            complexity=size.complexity if size else None,
            seconds=round(time.monotonic() - started, 1),
        )
        if reason is None:
            # Locked, so two workers can't give two variants the same number
            db.refresh(problem, with_for_update=True)
            reason = attempt.reason = copy_problem(candidate.statement, problem.variants)
        if reason is None:
            variant = Variant(
                number=max(variant.number for variant in problem.variants) + 1,
                title=candidate.title,
                statement=candidate.statement,
                solution=candidate.solution,
                solution_language=language,
                approved=False,
                tests=[
                    TestCase(
                        position=position,
                        input=given,
                        expected_output=expected,
                        sample=position < samples,
                    )
                    for position, (given, expected) in enumerate(candidate.tests)
                ],
            )
            problem.variants.append(variant)
            db.flush()
            attempt.accepted, attempt.variant_id = True, variant.id
            db.add(attempt)
            # Graded like any solution check, so the variant shows as passed like the original
            grading.submit(
                db, variant, None, SubmissionKind.solution_check, language, variant.solution
            )
            db.commit()
            return
        db.add(attempt)
        db.commit()
    raise JobFailed(f"No usable variant after {ATTEMPTS} tries. The last was rejected: {reason}.")
