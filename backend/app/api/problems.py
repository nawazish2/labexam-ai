"""Problems for the teacher: the original statement, its reference solution and its tests.
Saving a problem queues its solution to run against its own tests, so a wrong expected output
shows up before any student sees the problem."""

import re
from datetime import datetime
from typing import Annotated, Literal, Self

from fastapi import APIRouter, Depends, HTTPException, Response, status
from pydantic import (
    AfterValidator,
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
    model_validator,
)
from sqlalchemy import exists, func, select
from sqlalchemy.orm import Session

from app.api.health import get_sandbox
from app.auth import Teacher
from app.db import get_db
from app.grading import Checker, check_state, solution_checks, submit
from app.models import (
    DataFile,
    Exam,
    ExamQuestion,
    Problem,
    Submission,
    SubmissionKind,
    TestCase,
    Variant,
    utcnow,
)
from app.sandbox import SandboxClient, SandboxError
from app.variants import measure

router = APIRouter(prefix="/problems", tags=["problems"])

Db = Annotated[Session, Depends(get_db)]
LanguageName = Literal["c", "cpp", "java", "python", "sql"]
# Generous for lab problems, small enough that one problem can't fill the database
MAX_TEXT = 100_000
Title = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]
Statement = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=20_000)
]


class TestIn(BaseModel):
    input: str = Field(max_length=MAX_TEXT)
    expected_output: str = Field(max_length=MAX_TEXT)
    sample: bool = False


# Spare inputs for the viva's predict question: a few small ones are plenty
VivaInputs = Annotated[
    list[Annotated[str, StringConstraints(min_length=1, max_length=10_000)]],
    Field(max_length=5),
]


class FallbackIn(BaseModel):
    """A viva question for when the model can't write one, and what a good answer covers."""

    question: str = Field(min_length=1, max_length=1000)
    answer: str = Field(min_length=1, max_length=2000)


# Data files: CSV datasets and the like, text only. A few small files are what a lab needs,
# and every run gets all of them.
MAX_FILES = 5
MAX_FILE = 2_000_000
MAX_FILES_TOTAL = 4_000_000
FileName = Annotated[str, StringConstraints(pattern=r"^[A-Za-z0-9][A-Za-z0-9._-]{0,99}$")]
# The sandbox's own names next to the program: the student's source, what it compiles to and
# the SQL runner
RESERVED = re.compile(r"^(main(\..*)?|run_sql\.py|classes|.*\.(java|class))$", re.IGNORECASE)


class FileIn(BaseModel):
    """A data file. Without content it is the file of that name the problem already has."""

    name: FileName
    content: str | None = Field(None, max_length=MAX_FILE)


class FileOut(BaseModel):
    name: str
    size: int
    lines: int
    # The first few lines, so the teacher and students can see its columns
    preview: str


PREVIEW_LINES = 6


def file_out(name: str, content: str) -> FileOut:
    lines = content.splitlines()
    preview = "\n".join(line[:200] for line in lines[:PREVIEW_LINES])
    return FileOut(name=name, size=len(content.encode()), lines=len(lines), preview=preview)


def check_files(files: list[FileIn]) -> list[FileIn]:
    names = [file.name for file in files]
    if len(set(names)) < len(names):
        raise ValueError("Two data files have the same name.")
    if any(RESERVED.match(name) for name in names):
        raise ValueError(
            "A data file can't be named main.*, run_sql.py, classes or end in .java or .class: "
            "those names are the program's own."
        )
    return files


def data_files(problem: Problem | None, files: list[FileIn]) -> dict[str, str]:
    """The files by name, those without content taken from the problem as it is saved."""
    saved = problem.data if problem else {}
    data = {}
    for file in files:
        content = file.content if file.content is not None else saved.get(file.name)
        if content is None:
            raise HTTPException(
                status.HTTP_422_UNPROCESSABLE_CONTENT, f"Upload {file.name} again: it isn't saved."
            )
        data[file.name] = content
    if sum(len(content.encode()) for content in data.values()) > MAX_FILES_TOTAL:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT,
            f"The data files come to more than {MAX_FILES_TOTAL // 1_000_000} MB together.",
        )
    return data


class ProblemIn(BaseModel):
    title: Title
    statement: Statement
    solution: str = Field(min_length=1, max_length=MAX_TEXT)
    solution_language: LanguageName
    time_limit_ms: int = Field(2000, ge=100, le=10_000)
    memory_limit_mb: int = Field(256, ge=16, le=1024)
    tests: list[TestIn] = Field(min_length=1, max_length=50)
    # Inputs kept for the viva: the student is asked what their own code prints for one
    viva_inputs: VivaInputs = []
    # Without any, the viva falls back on general questions about the student's code
    viva_fallbacks: list[FallbackIn] = Field([], max_length=5)
    checker: Checker = "exact"
    tolerance: float = Field(0, ge=0, le=1_000_000)
    files: list[FileIn] = Field([], max_length=MAX_FILES)

    @model_validator(mode="after")
    def needs_a_hidden_test(self) -> Self:
        if all(test.sample for test in self.tests):
            raise ValueError("Add at least one hidden test: only hidden tests give marks.")
        check_files(self.files)
        return self


class TestOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    input: str
    expected_output: str
    sample: bool


class Check(BaseModel):
    """Whether the variant's own solution passes all its tests."""

    status: Literal["checking", "passed", "failed"]
    submission_id: int


class Size(BaseModel):
    """How long and how branchy the solution is (see app/variants.py); variants of one problem
    should be close to the original."""

    tokens: int
    complexity: int


class VariantOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    number: int
    title: str | None
    statement: str
    solution: str
    solution_language: str
    approved: bool
    tests: list[TestOut]
    viva_inputs: list[str]
    check: Check | None = None
    size: Size | None = None


class ProblemOut(BaseModel):
    id: int
    title: str
    time_limit_ms: int
    memory_limit_mb: int
    viva_fallbacks: list[FallbackIn]
    checker: Checker
    tolerance: float
    files: list[FileOut]
    created_at: datetime
    updated_at: datetime
    variants: list[VariantOut]


class ProblemSummary(BaseModel):
    id: int
    title: str
    variants: int
    # Versions students can get: approved, with a passing solution check
    pool: int
    # Generated variants the teacher hasn't approved yet
    waiting: int
    check: Check | None
    # The original's hidden tests, and how many exams use the problem
    hidden_tests: int
    exams: int
    # The original's solution language; an SQL problem makes an SQL-only exam
    language: str
    data_files: int
    updated_at: datetime


def latest_checks(db: Session, variant_ids: list[int]) -> dict[int, Check]:
    return {
        variant_id: Check(status=check_state(check), submission_id=check.id)
        for variant_id, check in solution_checks(db, variant_ids).items()
    }


def variant_out(variant: Variant, check: Check | None) -> VariantOut:
    size = measure(variant.solution_language, variant.solution)
    return VariantOut.model_validate(variant).model_copy(
        update={"check": check, "size": Size(tokens=size.tokens, complexity=size.complexity)}
    )


def problem_out(db: Session, problem: Problem) -> ProblemOut:
    checks = latest_checks(db, [variant.id for variant in problem.variants])
    return ProblemOut(
        id=problem.id,
        title=problem.title,
        time_limit_ms=problem.time_limit_ms,
        memory_limit_mb=problem.memory_limit_mb,
        viva_fallbacks=problem.viva_fallbacks,
        checker=problem.checker,
        tolerance=problem.tolerance,
        files=[file_out(file.name, file.content) for file in problem.files],
        created_at=problem.created_at,
        updated_at=problem.updated_at,
        variants=[variant_out(variant, checks.get(variant.id)) for variant in problem.variants],
    )


def get_problem(db: Session, problem_id: int) -> Problem:
    problem = db.get(Problem, problem_id)
    if problem is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "There is no such problem.")
    return problem


def has_answers(db: Session, problem: Problem) -> bool:
    return db.scalar(
        select(
            exists().where(
                Submission.variant_id == Variant.id,
                Variant.problem_id == problem.id,
                Submission.kind == SubmissionKind.answer,
            )
        )
    )


def in_exam(db: Session, problem: Problem, *, started: bool = False) -> bool:
    query = exists().where(ExamQuestion.problem_id == problem.id, ExamQuestion.exam_id == Exam.id)
    if started:
        query = query.where(Exam.started_at.is_not(None))
    return db.scalar(select(query))


def fill_settings(problem: Problem, body: ProblemIn, data: dict[str, str]) -> None:
    problem.title = body.title
    problem.time_limit_ms = body.time_limit_ms
    problem.memory_limit_mb = body.memory_limit_mb
    problem.viva_fallbacks = [item.model_dump() for item in body.viva_fallbacks]
    problem.checker = body.checker
    problem.tolerance = body.tolerance
    # Changed in place: a file removed and added back under its name would break the
    # one-name-per-problem rule when the inserts are flushed before the deletes
    saved = {file.name: file for file in problem.files}
    for name, content in data.items():
        if name in saved:
            saved[name].content = content
        else:
            problem.files.append(DataFile(name=name, content=content))
    for name, file in saved.items():
        if name not in data:
            problem.files.remove(file)


def fill_original(variant: Variant, body: ProblemIn) -> None:
    variant.statement = body.statement
    variant.solution = body.solution
    variant.solution_language = body.solution_language
    variant.viva_inputs = body.viva_inputs
    variant.tests = [
        TestCase(position=position, **test.model_dump()) for position, test in enumerate(body.tests)
    ]


class OutputsIn(BaseModel):
    solution: str = Field(min_length=1, max_length=MAX_TEXT)
    solution_language: LanguageName
    time_limit_ms: int = Field(2000, ge=100, le=10_000)
    memory_limit_mb: int = Field(256, ge=16, le=1024)
    inputs: list[Annotated[str, Field(max_length=MAX_TEXT)]] = Field(min_length=1, max_length=50)
    # The data files as they are in the form; those without content are the saved problem's
    problem_id: int | None = None
    files: Annotated[list[FileIn], AfterValidator(check_files)] = Field([], max_length=MAX_FILES)


class OutputOut(BaseModel):
    """What one run printed; `status` is the sandbox's, "Accepted" when it ran cleanly."""

    status: str
    output: str
    stderr: str


class OutputsOut(BaseModel):
    compile_error: str | None
    outputs: list[OutputOut]


@router.post("/outputs")
def solution_outputs(
    body: OutputsIn,
    teacher: Teacher,
    db: Db,
    sandbox: Annotated[SandboxClient, Depends(get_sandbox)],
) -> OutputsOut:
    """Runs a solution that isn't saved yet on each input and returns what it prints, so the
    teacher can fill in expected outputs, above all for SQL, whose results are whole tables.
    Saving still checks the solution against the outputs as they are then."""
    problem = get_problem(db, body.problem_id) if body.problem_id is not None else None
    data = data_files(problem, body.files)
    try:
        batch = sandbox.run_tests(
            body.solution_language,
            body.solution,
            body.inputs,
            time_limit_ms=body.time_limit_ms,
            memory_limit_mb=body.memory_limit_mb,
            files=data,
        )
    except SandboxError as error:
        raise HTTPException(
            status.HTTP_503_SERVICE_UNAVAILABLE, "The code sandbox isn't answering. Try again."
        ) from error
    if batch.compile_error:
        compiler = batch.compile_error
        return OutputsOut(compile_error=compiler.stderr or compiler.stdout, outputs=[])
    return OutputsOut(
        compile_error=None,
        outputs=[
            OutputOut(status=run.status, output=run.stdout, stderr=run.stderr) for run in batch.runs
        ],
    )


@router.get("")
def list_problems(teacher: Teacher, db: Db) -> list[ProblemSummary]:
    problems = db.scalars(
        select(Problem).order_by(Problem.updated_at.desc(), Problem.id.desc())
    ).all()
    checks = latest_checks(db, [v.id for problem in problems for v in problem.variants])

    exam_counts = dict(
        db.execute(
            select(ExamQuestion.problem_id, func.count()).group_by(ExamQuestion.problem_id)
        ).all()
    )

    def passes(variant: Variant) -> bool:
        return variant.id in checks and checks[variant.id].status == "passed"

    return [
        ProblemSummary(
            id=problem.id,
            title=problem.title,
            variants=len(problem.variants) - 1,
            pool=sum(variant.approved and passes(variant) for variant in problem.variants),
            waiting=sum(not variant.approved for variant in problem.variants),
            check=checks.get(problem.original.id),
            hidden_tests=sum(not test.sample for test in problem.original.tests),
            exams=exam_counts.get(problem.id, 0),
            language=problem.original.solution_language,
            data_files=len(problem.files),
            updated_at=problem.updated_at,
        )
        for problem in problems
    ]


@router.post("", status_code=status.HTTP_201_CREATED)
def create_problem(body: ProblemIn, teacher: Teacher, db: Db) -> ProblemOut:
    data = data_files(None, body.files)
    original = Variant(number=0)
    fill_original(original, body)
    problem = Problem(created_by=teacher.id, variants=[original], files=[])
    fill_settings(problem, body, data)
    db.add(problem)
    db.flush()
    submit(
        db,
        original,
        teacher,
        SubmissionKind.solution_check,
        original.solution_language,
        original.solution,
    )
    db.commit()
    return problem_out(db, problem)


@router.get("/{problem_id}")
def read_problem(problem_id: int, teacher: Teacher, db: Db) -> ProblemOut:
    return problem_out(db, get_problem(db, problem_id))


@router.put("/{problem_id}")
def update_problem(problem_id: int, body: ProblemIn, teacher: Teacher, db: Db) -> ProblemOut:
    """Replaces the title, limits and the original's statement, solution and tests, then checks
    the solution again. Generated variants stay as they are, but are checked again too when the
    data files or the way outputs are compared change, as both decide whether they pass."""
    problem = get_problem(db, problem_id)
    if has_answers(db, problem):
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            "Students have answered this problem, so its tests can't change any more.",
        )
    if in_exam(db, problem, started=True):
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            "This problem is in an exam that has started, so it can't change any more.",
        )
    if (body.solution_language == "sql") != (problem.original.solution_language == "sql") and (
        len(problem.variants) > 1 or in_exam(db, problem)
    ):
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT,
            "Its versions or an exam rely on it being an SQL problem or not: "
            "make a new problem instead.",
        )
    data = data_files(problem, body.files)
    shared = (problem.data, problem.checker, problem.tolerance)
    fill_settings(problem, body, data)
    problem.updated_at = utcnow()  # also when only the tests changed
    fill_original(problem.original, body)
    db.flush()
    recheck = problem.variants if shared != (data, body.checker, body.tolerance) else []
    for variant in [problem.original, *(variant for variant in recheck if variant.number)]:
        submit(
            db,
            variant,
            teacher,
            SubmissionKind.solution_check,
            variant.solution_language,
            variant.solution,
        )
    db.commit()
    db.refresh(problem)
    return problem_out(db, problem)


@router.delete("/{problem_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_problem(problem_id: int, teacher: Teacher, db: Db) -> Response:
    problem = get_problem(db, problem_id)
    if has_answers(db, problem):
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            "Students have answered this problem, so it can't be deleted.",
        )
    if in_exam(db, problem):
        raise HTTPException(
            status.HTTP_409_CONFLICT, "An exam uses this problem. Delete the exam first."
        )
    db.delete(problem)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
