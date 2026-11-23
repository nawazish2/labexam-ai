"""Variants for the teacher: asking the language model for more, following the jobs, adding
their own, editing, approving and deleting. Only approved variants whose solution passes go to
students (app.exams.variant_pool). The original, V0, is changed through the problem itself."""

from datetime import datetime
from typing import Self

from fastapi import APIRouter, HTTPException, Response, status
from pydantic import BaseModel, ConfigDict, Field, model_validator
from sqlalchemy import exists, func, select
from sqlalchemy.orm import Session

from app.api.problems import (
    Db,
    LanguageName,
    ProblemOut,
    Statement,
    TestIn,
    Title,
    VivaInputs,
    get_problem,
    latest_checks,
    problem_out,
)
from app.auth import Teacher
from app.grading import submit
from app.jobs import enqueue
from app.models import (
    Answer,
    Exam,
    ExamSession,
    Job,
    JobKind,
    JobStatus,
    Problem,
    Submission,
    SubmissionKind,
    TestCase,
    User,
    Variant,
    VariantAttempt,
)

router = APIRouter(prefix="/problems/{problem_id}", tags=["variants"])

# Far more than an exam needs (10 to 15), and a cap on how long the AI lane can be kept busy
MAX_VARIANTS = 30


class GenerateIn(BaseModel):
    count: int = Field(ge=1, le=15)


class VariantIn(BaseModel):
    title: Title | None = None
    statement: Statement
    solution: str = Field(min_length=1, max_length=100_000)
    solution_language: LanguageName
    tests: list[TestIn] = Field(min_length=1, max_length=50)
    viva_inputs: VivaInputs = []

    @model_validator(mode="after")
    def needs_a_hidden_test(self) -> Self:
        if all(test.sample for test in self.tests):
            raise ValueError("Add at least one hidden test: only hidden tests give marks.")
        return self


class ApprovalIn(BaseModel):
    approved: bool


class FailedJob(BaseModel):
    error: str | None
    finished_at: datetime | None


class AttemptOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    accepted: bool
    variant_id: int | None
    reason: str | None
    tokens: int | None
    complexity: int | None
    seconds: float
    created_at: datetime


class GenerationOut(BaseModel):
    """Variants asked for and not made yet, the latest jobs that gave up, and what happened to
    each recent candidate."""

    queued: int
    running: int
    failed: list[FailedJob]
    attempts: list[AttemptOut]


def generation_out(db: Session, problem: Problem) -> GenerationOut:
    jobs = select(Job).where(Job.kind == JobKind.generate_variant, Job.subject_id == problem.id)
    counts = dict(
        db.execute(
            select(Job.status, func.count())
            .where(Job.kind == JobKind.generate_variant, Job.subject_id == problem.id)
            .group_by(Job.status)
        ).all()
    )
    failed = db.scalars(
        jobs.where(Job.status == JobStatus.failed).order_by(Job.id.desc()).limit(10)
    ).all()
    attempts = db.scalars(
        select(VariantAttempt)
        .where(VariantAttempt.problem_id == problem.id)
        .order_by(VariantAttempt.id.desc())
        .limit(20)
    ).all()
    return GenerationOut(
        queued=counts.get(JobStatus.pending, 0),
        running=counts.get(JobStatus.running, 0),
        failed=[FailedJob(error=job.error, finished_at=job.finished_at) for job in failed],
        attempts=[AttemptOut.model_validate(attempt) for attempt in attempts],
    )


def get_variant(problem: Problem, variant_id: int) -> Variant:
    variant = next((v for v in problem.variants if v.id == variant_id), None)
    if variant is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "This problem has no such variant.")
    if variant.number == 0:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            "This is the original: change it through the problem itself.",
        )
    return variant


def seated_in(db: Session, variant: Variant, *, started: bool = False) -> bool:
    query = exists().where(
        Answer.variant_id == variant.id,
        Answer.session_id == ExamSession.id,
        ExamSession.exam_id == Exam.id,
    )
    if started:
        query = query.where(Exam.started_at.is_not(None))
    return db.scalar(select(query))


def same_kind(problem: Problem, body: VariantIn) -> None:
    """Every version of an SQL problem is SQL, and no version of another problem is: an exam
    offers SQL alone or no SQL, whichever version a student gets."""
    if (body.solution_language == "sql") != (problem.original.solution_language == "sql"):
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT,
            "A version of an SQL problem is answered in SQL, "
            "and a version of any other problem isn't.",
        )


def fill(variant: Variant, body: VariantIn) -> None:
    variant.title = body.title
    variant.statement = body.statement
    variant.solution = body.solution
    variant.solution_language = body.solution_language
    variant.viva_inputs = body.viva_inputs
    variant.tests = [
        TestCase(position=position, **test.model_dump()) for position, test in enumerate(body.tests)
    ]


def check(db: Session, variant: Variant, teacher: User) -> None:
    """Queues the variant's solution against its own tests."""
    db.flush()
    submit(
        db,
        variant,
        teacher,
        SubmissionKind.solution_check,
        variant.solution_language,
        variant.solution,
    )


@router.post("/variants/generate", status_code=status.HTTP_202_ACCEPTED)
def generate_variants(problem_id: int, body: GenerateIn, teacher: Teacher, db: Db) -> GenerationOut:
    """Queues one job per variant asked for. The worker's AI lane makes them one at a time, a
    minute or two each on a laptop; each waits for the teacher's approval."""
    problem = get_problem(db, problem_id)
    original = latest_checks(db, [problem.original.id]).get(problem.original.id)
    if original is None or original.status != "passed":
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            "Wait for the original's solution check to finish first."
            if original and original.status == "checking"
            else "The original's solution doesn't pass its own tests. Fix the problem first: "
            "variants are made from it.",
        )
    queued = db.scalar(
        select(func.count()).where(
            Job.kind == JobKind.generate_variant,
            Job.subject_id == problem.id,
            Job.status.in_([JobStatus.pending, JobStatus.running]),
        )
    )
    room = MAX_VARIANTS - (len(problem.variants) - 1) - queued
    if body.count > room:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            f"A problem can have up to {MAX_VARIANTS} variants, so {max(room, 0)} more can be "
            "asked for. Delete some first.",
        )
    for _ in range(body.count):
        enqueue(db, JobKind.generate_variant, problem.id)
    db.commit()
    return generation_out(db, problem)


@router.get("/generation")
def read_generation(problem_id: int, teacher: Teacher, db: Db) -> GenerationOut:
    return generation_out(db, get_problem(db, problem_id))


@router.post("/variants", status_code=status.HTTP_201_CREATED)
def create_variant(problem_id: int, body: VariantIn, teacher: Teacher, db: Db) -> ProblemOut:
    """A variant the teacher wrote, approved from the start."""
    same_kind(get_problem(db, problem_id), body)
    # Locked, so a variant being generated at the same time can't take the same number
    problem = db.get(Problem, problem_id, with_for_update=True, populate_existing=True)
    if len(problem.variants) - 1 >= MAX_VARIANTS:
        raise HTTPException(
            status.HTTP_409_CONFLICT, f"A problem can have up to {MAX_VARIANTS} variants."
        )
    variant = Variant(number=max(v.number for v in problem.variants) + 1, approved=True)
    fill(variant, body)
    problem.variants.append(variant)
    check(db, variant, teacher)
    db.commit()
    return problem_out(db, problem)


@router.put("/variants/{variant_id}")
def update_variant(
    problem_id: int, variant_id: int, body: VariantIn, teacher: Teacher, db: Db
) -> ProblemOut:
    """Replaces the variant and checks its solution again. Approval stays as it was."""
    problem = get_problem(db, problem_id)
    variant = get_variant(problem, variant_id)
    same_kind(problem, body)
    answered = exists().where(
        Submission.variant_id == variant.id, Submission.kind == SubmissionKind.answer
    )
    if db.scalar(select(answered)) or seated_in(db, variant, started=True):
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            "Students have this variant in an exam that has started, so it can't change any more.",
        )
    fill(variant, body)
    check(db, variant, teacher)
    db.commit()
    db.refresh(problem)
    return problem_out(db, problem)


@router.patch("/variants/{variant_id}")
def approve_variant(
    problem_id: int, variant_id: int, body: ApprovalIn, teacher: Teacher, db: Db
) -> ProblemOut:
    """Approving puts the variant in the pool for seating, once its solution check passes.
    Students already seated keep the variant they have until they are seated again."""
    problem = get_problem(db, problem_id)
    get_variant(problem, variant_id).approved = body.approved
    db.commit()
    return problem_out(db, problem)


@router.delete("/variants/{variant_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_variant(problem_id: int, variant_id: int, teacher: Teacher, db: Db) -> Response:
    problem = get_problem(db, problem_id)
    variant = get_variant(problem, variant_id)
    if seated_in(db, variant):
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            "Students are seated with this variant. Seat them again without it, or delete the "
            "exam, first.",
        )
    problem.variants.remove(variant)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
