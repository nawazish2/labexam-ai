"""Problem variants. The LLM rewrites the teacher's problem into a new one that tests the same
idea at the same difficulty, with its own reference solution and tests. It works in two steps,
because a small model asked only to "make it different" mostly restates the original:

1. It lists a few different tasks on the same skill, one sentence each ("print the longest
   word"), leaving out the variants that already exist.
2. It writes the question for one of those tasks: statement, solution, a second brute-force
   solution and test inputs. The expected outputs come from running the solution in the
   sandbox, as a model gets sums wrong in its head far more often than in code.

Each candidate is checked before a teacher sees it, and thrown away if:

1. its statement is a near copy of the original or of another variant;
2. its solution is much longer or more complex than the teacher's: lizard's token count and
   cyclomatic complexity must each be within about 30%, so no seat gets a harder question;
3. its solution fails on any of its test inputs, or its brute-force solution prints something
   else for any of them. Two solutions written two ways that agree are very likely right;
4. its solution prints an existing variant's expected outputs on all of that variant's tests:
   then it asks for the same thing in other words.

Problems with data files (ML labs) skip the brute-force check: a model's score has no simpler
second way to get it. SQL problems (DBMS labs) keep the original's test databases: a variant
is a new question on the same tables, its expected outputs are what its query returns, and it
is thrown away if the query fails, returns nothing on every database, or returns exactly what
the original's does.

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

TESTS_FIELD = {
    "type": "array",
    "items": {
        "type": "object",
        "properties": {"input": {"type": "string"}},
        "required": ["input"],
    },
}
# A program: tests are inputs only, and a second, brute-force solution checks the first
SCHEMA = {
    "type": "object",
    "properties": {
        "title": {"type": "string"},
        "statement": {"type": "string"},
        "solution": {"type": "string"},
        "check": {"type": "string"},
        "tests": TESTS_FIELD,
    },
    "required": ["title", "statement", "solution", "check", "tests"],
}
DATA_SCHEMA = {
    "type": "object",
    "properties": {
        "title": {"type": "string"},
        "statement": {"type": "string"},
        "solution": {"type": "string"},
        "tests": TESTS_FIELD,
    },
    "required": ["title", "statement", "solution", "tests"],
}
IDEAS = 5
IDEAS_SCHEMA = {
    "type": "object",
    "properties": {"ideas": {"type": "array", "items": {"type": "string"}}},
    "required": ["ideas"],
}
IDEAS_SYSTEM = """You plan the versions of a college lab exam question, so that students in \
neighbouring seats get different questions of the same difficulty. List {count} tasks, one \
short sentence each. Every task practises the same programming skill on the same kind of \
input as the original, and is about as hard, but asks for a different result: what is \
computed or printed must change, not only the story or the names. No task may be the \
original or one of the versions that already exist, and no two may be alike. Use only \
what the original's input gives: for an SQL question, only the tables and columns it \
describes. Don't make a task much easier than the original, such as only counting the items.

Answer with JSON only."""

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
- "check" is a second solution in {language} that gets the same answers the simplest, most \
obvious way (brute force is fine), written separately rather than copied from the first.
- Write {tests} test inputs, small ones including edge cases. Give only the inputs: the \
expected outputs come from running your solution, and both solutions must print the same \
for every input. The first {samples} are shown to students as examples; the rest stay hidden.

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
- Write {tests} test inputs, each different. Give only the inputs: the expected outputs \
come from running your solution. The first {samples} are shown to students as examples; the \
rest stay hidden.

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
    # Test inputs with their expected outputs, which are empty until the solution has run
    tests: list[tuple[str, str]]
    check: str = ""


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


def parse(answer: Any, *, with_tests: bool = True, with_check: bool = False) -> Candidate:
    """The model's answer as a candidate, or a ValueError saying what is wrong with it."""
    if not isinstance(answer, dict):
        raise ValueError("the answer wasn't a JSON object")
    fields = {}
    names = ["title", "statement", "solution"] + (["check"] if with_check else [])
    for field in names:
        limit = {"title": 200, "statement": 20_000}.get(field, 100_000)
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
    inputs = []
    for test in tests:
        given = test.get("input") if isinstance(test, dict) else None
        if not isinstance(given, str):
            raise ValueError("every test needs an input")
        if len(given) > 10_000:
            raise ValueError("a test was too big; tests should be small")
        inputs.append(given if given.endswith("\n") or not given else given + "\n")
    if len(set(inputs)) < len(inputs):
        raise ValueError("two tests had the same input")
    return Candidate(tests=[(given, "") for given in inputs], **fields)


def shorten(text: str, limit: int = 80) -> str:
    text = " ".join(text.split())
    return text if len(text) <= limit else text[: limit - 3] + "..."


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
    tests = [(test.input, output) for test, output in zip(original.tests, outputs, strict=True)]
    found = dict(tests)
    for variant in problem.variants:
        if variant.tests and all(
            test.input in found and grading.same_output(found[test.input], test.expected_output)
            for test in variant.tests
        ):
            same = f"its query returns exactly what V{variant.number}'s does"
            return [], f"{same}, so it is the same question"
    return tests, None


def same_task(
    candidate: Candidate, language: str, problem: Problem, sandbox: SandboxClient
) -> str | None:
    """Two statements can be worded quite differently and still ask for the same thing. So
    the candidate's solution runs on every existing variant's test inputs, all in one batch,
    and if it prints that variant's expected outputs on all of them, it is the same task."""
    existing = [variant for variant in problem.variants if variant.tests]
    inputs = [test.input for variant in existing for test in variant.tests]
    if not inputs:
        return None
    batch = sandbox.run_tests(
        language,
        candidate.solution,
        inputs,
        time_limit_ms=problem.time_limit_ms,
        memory_limit_mb=problem.memory_limit_mb,
        files=problem.data,
    )
    if batch.compile_error:
        return None  # it compiled a moment ago, so this is the sandbox's problem, not a copy
    runs = iter(batch.runs)
    for variant in existing:
        results = [next(runs) for _ in variant.tests]
        if all(
            result.ok and grading.same_output(result.stdout, test.expected_output)
            for result, test in zip(results, variant.tests, strict=True)
        ):
            return (
                f"its solution gives the same answers as V{variant.number}'s on all of "
                f"V{variant.number}'s tests, so it is the same task as V{variant.number} "
                f"({variant.title or 'the original'})"
            )
    return None


def run_solution(
    candidate: Candidate, language: str, problem: Problem, sandbox: SandboxClient
) -> tuple[list[tuple[str, str]], str | None]:
    """The candidate's test inputs with what its solution prints for each, or why the solution
    is no good."""
    return run(candidate.solution, "solution", candidate, language, problem, sandbox)


def run(
    source: str,
    name: str,
    candidate: Candidate,
    language: str,
    problem: Problem,
    sandbox: SandboxClient,
) -> tuple[list[tuple[str, str]], str | None]:
    batch = sandbox.run_tests(
        language,
        source,
        [given for given, _ in candidate.tests],
        time_limit_ms=problem.time_limit_ms,
        memory_limit_mb=problem.memory_limit_mb,
        files=problem.data,
    )
    if batch.compile_error:
        error = batch.compile_error.stderr or batch.compile_error.stdout
        return [], f"its {name} didn't compile: {shorten(error, 200)}"
    for number, result in enumerate(batch.runs, start=1):
        if not result.ok:
            error = shorten(
                result.stderr.strip().splitlines()[-1] if result.stderr.strip() else result.status,
                200,
            )
            return [], f"its {name} failed on test {number}: {error}"
        if not result.stdout.strip():
            return [], f"its {name} printed nothing on test {number}"
    tests = [
        (given, result.stdout)
        for (given, _), result in zip(candidate.tests, batch.runs, strict=True)
    ]
    return tests, None


def cross_check(
    candidate: Candidate, language: str, problem: Problem, sandbox: SandboxClient
) -> str | None:
    """Why the brute-force solution disagrees with the solution's outputs, or None. The
    candidate's tests already hold what the solution printed."""
    checked, reason = run(
        candidate.check, "brute-force solution", candidate, language, problem, sandbox
    )
    if reason:
        return reason
    for number, ((given, expected), (_, output)) in enumerate(
        zip(candidate.tests, checked, strict=True), start=1
    ):
        if not grading.same_output(output, expected):
            return (
                f"for test {number} (input {shorten(given)!r}) its solution printed "
                f"{shorten(expected)!r} but its brute-force solution printed {shorten(output)!r}"
            )
    return None


def ideas(problem: Problem, llm: LLMClient) -> list[str]:
    """A few different tasks for new variants, or none if the model's answer is no good (the
    variant is then asked for without one)."""
    original = problem.original
    lines = [
        f"Original question: {original.title or problem.title}",
        "",
        original.statement,
    ]
    others = [variant for variant in problem.variants if variant.number > 0]
    if others:
        lines += ["", "Versions that already exist:"]
        lines += [f"- {v.title}: {first_sentence(v.statement)}" for v in others]
    try:
        answer = llm.chat_json(IDEAS_SYSTEM.format(count=IDEAS), "\n".join(lines), IDEAS_SCHEMA)
    except ValueError:
        return []
    found = answer.get("ideas") if isinstance(answer, dict) else None
    if not isinstance(found, list):
        return []
    tasks = [" ".join(idea.split())[:300] for idea in found if isinstance(idea, str)]
    return list(dict.fromkeys(task for task in tasks if task))


def first_sentence(text: str) -> str:
    return shorten(text.split(". ")[0], 120)


def prompt(problem: Problem, rejected_because: str | None, task: str | None = None) -> str:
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
            "The expected outputs come from running your solution, so make sure it runs on "
            "these files exactly as they are.",
        ]
    others = [variant for variant in problem.variants if variant.number > 0]
    if others:
        lines += ["", "Variants that already exist; make yours different from every one:"]
        lines += [f"- {v.title}: {first_sentence(v.statement)}" for v in others]
    if task:
        lines += ["", f"Write the variant for this task: {task}"]
    if rejected_because:
        lines += [
            "",
            f"Your last variant was rejected because {rejected_because}. Write a new one.",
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
            DATA_SCHEMA,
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
    is_program = not is_sql and not problem.files
    tasks = ideas(problem, llm)
    reason = None
    for number in range(ATTEMPTS):
        started = time.monotonic()
        size = None
        # Jobs for the same problem run one after another, so each starts on a different idea
        start = len(problem.variants) - 1
        task = tasks[(start + number) % len(tasks)] if tasks else None
        try:
            answer = llm.chat_json(system, prompt(problem, reason, task), schema)
            candidate = parse(answer, with_tests=not is_sql, with_check=is_program)
            size = measure(language, candidate.solution)
            reason = copy_problem(candidate.statement, problem.variants) or size_problem(base, size)
            if reason is None and is_sql:
                tests, reason = sql_tests(candidate, problem, sandbox)
                candidate = replace(candidate, tests=tests)
            elif reason is None:
                tests, reason = run_solution(candidate, language, problem, sandbox)
                candidate = replace(candidate, tests=tests)
                if reason is None and is_program:
                    reason = cross_check(candidate, language, problem, sandbox) or same_task(
                        candidate, language, problem, sandbox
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
