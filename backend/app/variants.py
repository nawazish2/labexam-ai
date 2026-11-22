"""Problem variants. The LLM rewrites the teacher's problem into a new one that tests the same
idea at the same difficulty, with its own reference solution and tests. Each candidate is
checked before a teacher sees it, and thrown away if:

1. its statement is a near copy of the original or of another variant;
2. its solution is much longer or more complex than the teacher's: lizard's token count and
   cyclomatic complexity must each be within about 30%, so no seat gets a harder question;
3. its solution fails any of its own tests in the sandbox. The model writes the expected
   outputs itself, so the two have to agree.

SQL problems (DBMS labs) keep the original's test databases: a variant is a new question on the
same tables, its expected outputs are what its query returns, and it is thrown away if the
query fails, returns nothing on every database, or returns exactly what the original's does.

After a rejection the model is told why and asked again, up to ATTEMPTS times per variant.
Every candidate, kept or not, is logged in variant_attempts. Kept variants still need the
teacher's approval before any student gets one. `python -m app.variant_check` tries it all.
"""

import re
import textwrap
import time
from dataclasses import dataclass, replace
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
# How many of a generated variant's tests become spare inputs for the viva
VIVA_INPUTS = 2
FILE_NAMES = {"c": "main.c", "cpp": "main.cpp", "java": "Main.java", "python": "main.py"}
LANGUAGE_NAMES = {"c": "C", "cpp": "C++", "java": "Java", "python": "Python 3", "sql": "SQL"}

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


DATA_SYSTEM = """You write variants of data and machine learning questions for college lab \
exams. A variant is a new question on the same data files that tests the same idea (the same \
kind of model, preprocessing or analysis) at the same difficulty as the original, so it is \
fair to give it to the student in the next seat. It must ask for a different result, so a \
neighbour's answer doesn't help: change what has to be computed or predicted, not only the \
wording.

Rules:
- Use only the data files the original uses, by the same names; the students get the same \
files. The statement describes the columns it needs the way the original does.
- The program reads any parameters from standard input and prints only the answer: no prompts \
or explanations.
- The statement says exactly what to print and how to round it. Anything random gets a fixed \
random_state, so the answer is the same on every run.
- The reference solution is in {language}. It may use numpy, pandas and scikit-learn, as the \
original does; nothing else beyond the standard library is installed.
- Outputs are compared {compared}.
- Write {tests} tests, each with a different input. Their expected outputs are worked out by \
running your solution, so give your best estimate. The first {samples} are shown to students \
as examples; the rest stay hidden.

Answer with JSON only."""

COMPARED = {
    "exact": "exactly, word for word",
    "close": "number by number, allowing a difference of {tolerance} either way",
    "at_least": "number by number: a number passes if it is at least the expected one, "
    "less {tolerance}",
}


SQL_SCHEMA = {
    "type": "object",
    "properties": {
        "title": {"type": "string"},
        "statement": {"type": "string"},
        "solution": {"type": "string"},
    },
    "required": ["title", "statement", "solution"],
}

SQL_SYSTEM = """You write variants of SQL questions for college DBMS lab exams. A variant \
is a new question on the same tables that tests the same SQL idea (the same kind of join, \
grouping, subquery or filter) at the same difficulty, so it is fair to give it to the student \
in the next seat. It must ask for a different result, so a neighbour's query doesn't help: \
change what has to be found, not only the wording.

Rules:
- Use only the tables and columns the original question uses; the students get the same \
database. The statement describes the tables the way the original does.
- The statement says exactly which columns to return and in what order, and how to order the \
rows if the order matters.
- The reference solution is one SQLite query.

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


SQL_NOISE = re.compile(r"'(?:[^']|'')*'|--[^\n]*|/\*[\s\S]*?\*/")
SQL_BRANCHES = re.compile(
    r"\b(?:where|join|having|when|union|intersect|except|exists|group\s+by)\b", re.IGNORECASE
)


def measure_sql(source: str) -> Size:
    """lizard doesn't read SQL. Tokens are words and symbols; each clause that adds a condition
    or a branch (WHERE, JOIN, GROUP BY, HAVING, CASE WHEN, a set operation, a subquery) counts
    one, like a branch in a program."""
    code = SQL_NOISE.sub(" x ", source)
    tokens = len(re.findall(r"\w+|[^\w\s]", code))
    subqueries = max(len(re.findall(r"\bselect\b", code, re.IGNORECASE)) - 1, 0)
    return Size(tokens=tokens, complexity=1 + len(SQL_BRANCHES.findall(code)) + subqueries)


def measure(language: str, source: str) -> Size:
    """lizard's token count (which ignores formatting) and total cyclomatic complexity."""
    if language == "sql":
        return measure_sql(source)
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


def words(text: str) -> list[str]:
    """The statement's words, with every one-letter name and every number made the same, so
    a variant that only renames x and y to m and n, or changes 5 to 7, still counts as a copy."""
    return [
        "#" if len(w) == 1 or w.isdigit() else w for w in re.findall(r"[a-z0-9]+", text.lower())
    ]


def similarity(one: str, other: str) -> float:
    return SequenceMatcher(None, words(one), words(other)).ratio()


def copy_problem(statement: str, variants: list[Variant]) -> str | None:
    for variant in variants:
        if similarity(statement, variant.statement) > MAX_SIMILARITY:
            return f"its statement is almost the same as V{variant.number}'s"
    return None


def parse(answer: Any, *, with_tests: bool = True) -> Candidate:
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
    if not with_tests:
        return Candidate(tests=[], **fields)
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
        files=problem.data,
    )
    if batch.compile_error:
        error = batch.compile_error.stderr or batch.compile_error.stdout
        return f"its solution didn't compile: {shorten(error, 200)}"
    for number, ((given, expected), run) in enumerate(
        zip(candidate.tests, batch.runs, strict=True), start=1
    ):
        result = grading.verdict(run, expected, problem.checker, problem.tolerance)
        if result == Verdict.wrong_answer:
            return (
                f"for test {number} (input {shorten(given)!r}) its solution printed "
                f"{shorten(run.stdout)!r} but the test expects {shorten(expected)!r}"
            )
        if result != Verdict.passed:
            return f"its solution hit a {result.replace('_', ' ')} on test {number}"
    return None


def sql_tests(
    candidate: Candidate, problem: Problem, sandbox: SandboxClient
) -> tuple[list[tuple[str, str]], str | None]:
    """The original's test databases with what the candidate's query returns on each, or why
    the query is no good."""
    original = problem.original
    batch = sandbox.run_tests(
        "sql",
        candidate.solution,
        [test.input for test in original.tests],
        time_limit_ms=problem.time_limit_ms,
        memory_limit_mb=problem.memory_limit_mb,
        files=problem.data,
    )
    for number, run in enumerate(batch.runs, start=1):
        if not run.ok:
            error = shorten(run.stderr or run.status, 200)
            return [], f"its query failed on test {number}: {error}"
    outputs = [run.stdout for run in batch.runs]
    if not any(output.strip() for output in outputs):
        return [], "its query returns no rows on any of the test databases"
    if all(
        grading.same_output(output, test.expected_output)
        for output, test in zip(outputs, original.tests, strict=True)
    ):
        return [], "its query returns exactly what the original's does, so it is the same question"
    tests = [(test.input, output) for test, output in zip(original.tests, outputs, strict=True)]
    return tests, None


def data_tests(
    candidate: Candidate, language: str, problem: Problem, sandbox: SandboxClient
) -> tuple[list[tuple[str, str]], str | None]:
    """The candidate's test inputs with what its solution prints for each, or why the solution
    is no good. With data files (an ML lab's dataset, say) nobody can work out the expected
    outputs by hand, the model included, so they come from running the solution."""
    batch = sandbox.run_tests(
        language,
        candidate.solution,
        [given for given, _ in candidate.tests],
        time_limit_ms=problem.time_limit_ms,
        memory_limit_mb=problem.memory_limit_mb,
        files=problem.data,
    )
    if batch.compile_error:
        error = batch.compile_error.stderr or batch.compile_error.stdout
        return [], f"its solution didn't compile: {shorten(error, 200)}"
    for number, run in enumerate(batch.runs, start=1):
        if not run.ok:
            error = shorten(
                run.stderr.strip().splitlines()[-1] if run.stderr.strip() else run.status, 200
            )
            return [], f"its solution failed on test {number}: {error}"
        if not run.stdout.strip():
            return [], f"its solution printed nothing on test {number}"
    tests = [
        (given, run.stdout) for (given, _), run in zip(candidate.tests, batch.runs, strict=True)
    ]
    return tests, None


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
    if problem.files:
        lines += ["", "Data files the program reads from its own folder (every variant uses them):"]
        for file in problem.files:
            head = "\n".join(line[:200] for line in file.content.splitlines()[:5])
            lines += [f"{file.name}, first lines:", head]
        lines += [
            "Each expected output is worked out by running your solution, so make sure it "
            "runs on these files exactly as they are.",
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
    is_sql = language == "sql"
    if is_sql:
        # The same databases as the original, with its samples shown as samples
        samples = sum(test.sample for test in original.tests)
        system, schema = SQL_SYSTEM, SQL_SCHEMA
    elif problem.files:
        system, schema = (
            DATA_SYSTEM.format(
                language=LANGUAGE_NAMES[language],
                compared=COMPARED[problem.checker].format(tolerance=problem.tolerance),
                tests=f"{TESTS[0]} to {TESTS[0] + 2}",
                samples=samples,
            ),
            SCHEMA,
        )
    else:
        system, schema = (
            SYSTEM.format(
                language=LANGUAGE_NAMES[language],
                tests=f"{TESTS[0]} to {TESTS[0] + 2}",
                samples=samples,
            ),
            SCHEMA,
        )
    reason = None
    for _ in range(ATTEMPTS):
        started = time.monotonic()
        size = None
        try:
            answer = llm.chat_json(system, prompt(problem, reason), schema)
            candidate = parse(answer, with_tests=not is_sql)
            size = measure(language, candidate.solution)
            reason = copy_problem(candidate.statement, problem.variants) or size_problem(base, size)
            if reason is None and is_sql:
                tests, reason = sql_tests(candidate, problem, sandbox)
                candidate = replace(candidate, tests=tests)
            elif reason is None and problem.files:
                tests, reason = data_tests(candidate, language, problem, sandbox)
                candidate = replace(candidate, tests=tests)
            elif reason is None:
                reason = test_problem(candidate, language, problem, sandbox)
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
            # The last two tests' inputs are kept for the viva instead of being hidden tests:
            # the solution ran cleanly on them, and no student sees them before handing in.
            # (An SQL test's input is a whole database, which nobody predicts aloud.)
            tests, viva_inputs = candidate.tests, []
            if not is_sql and len(tests) - samples > VIVA_INPUTS + 2:
                viva_inputs = [given for given, _ in tests[-VIVA_INPUTS:]]
                tests = tests[:-VIVA_INPUTS]
            variant = Variant(
                number=max(variant.number for variant in problem.variants) + 1,
                title=candidate.title,
                statement=candidate.statement,
                solution=candidate.solution,
                solution_language=language,
                approved=False,
                viva_inputs=viva_inputs,
                tests=[
                    TestCase(
                        position=position,
                        input=given,
                        expected_output=expected,
                        sample=original.tests[position].sample if is_sql else position < samples,
                    )
                    for position, (given, expected) in enumerate(tests)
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
