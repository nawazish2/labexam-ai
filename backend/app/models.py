"""Database tables. The full list of 17 is in docs/architecture.md; each one is added with the
feature that needs it, through an Alembic migration."""

import enum
from datetime import UTC, datetime

from sqlalchemy import (
    Boolean,
    DateTime,
    Enum,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db import Base


def utcnow() -> datetime:
    return datetime.now(UTC)


class Role(enum.StrEnum):
    teacher = "teacher"
    student = "student"


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(120))
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    # Students sign in with their roll number; teachers have none and sign in with their email
    roll_no: Mapped[str | None] = mapped_column(String(20), unique=True, index=True)
    role: Mapped[Role] = mapped_column(Enum(Role, name="user_role"))
    password_hash: Mapped[str] = mapped_column(String(255))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class Problem(Base):
    """A lab problem. What students actually get are its variants (see Variant)."""

    __tablename__ = "problems"

    id: Mapped[int] = mapped_column(primary_key=True)
    title: Mapped[str] = mapped_column(String(200))
    # Limits for one test; Java gets twice the time and some extra memory (see app/sandbox.py)
    time_limit_ms: Mapped[int] = mapped_column(Integer, default=2000)
    memory_limit_mb: Mapped[int] = mapped_column(Integer, default=256)
    # Kept when the teacher's account is removed
    created_by: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    variants: Mapped[list["Variant"]] = relationship(
        back_populates="problem", cascade="all, delete-orphan", order_by="Variant.number"
    )

    @property
    def original(self) -> "Variant":
        return self.variants[0]


class Variant(Base):
    """One version of a problem: a statement, a reference solution and its own tests.
    Number 0 is the teacher's original; generated versions are numbered from 1 (V1, V2, ...)."""

    __tablename__ = "variants"
    __table_args__ = (UniqueConstraint("problem_id", "number"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    problem_id: Mapped[int] = mapped_column(ForeignKey("problems.id", ondelete="CASCADE"))
    number: Mapped[int] = mapped_column(Integer)
    statement: Mapped[str] = mapped_column(Text)
    solution: Mapped[str] = mapped_column(Text)
    solution_language: Mapped[str] = mapped_column(String(10))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    problem: Mapped[Problem] = relationship(back_populates="variants")
    tests: Mapped[list["TestCase"]] = relationship(
        back_populates="variant", cascade="all, delete-orphan", order_by="TestCase.position"
    )


class TestCase(Base):
    """Sample tests are shown to students; only hidden tests count towards marks."""

    __tablename__ = "test_cases"
    __test__ = False  # not a pytest test class

    id: Mapped[int] = mapped_column(primary_key=True)
    variant_id: Mapped[int] = mapped_column(
        ForeignKey("variants.id", ondelete="CASCADE"), index=True
    )
    position: Mapped[int] = mapped_column(Integer)
    input: Mapped[str] = mapped_column(Text)
    expected_output: Mapped[str] = mapped_column(Text)
    sample: Mapped[bool] = mapped_column(Boolean, default=False)

    variant: Mapped[Variant] = relationship(back_populates="tests")


class SubmissionKind(enum.StrEnum):
    answer = "answer"  # a student's answer in an exam
    solution_check = "solution_check"  # a variant's own solution run against its tests
    teacher_run = "teacher_run"  # any code a teacher tries against a variant


class SubmissionStatus(enum.StrEnum):
    queued = "queued"
    grading = "grading"
    graded = "graded"
    compile_error = "compile_error"
    # The sandbox failed, not the code; the teacher can grade it again
    failed = "failed"


class Submission(Base):
    __tablename__ = "submissions"

    id: Mapped[int] = mapped_column(primary_key=True)
    variant_id: Mapped[int] = mapped_column(
        ForeignKey("variants.id", ondelete="CASCADE"), index=True
    )
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    kind: Mapped[SubmissionKind] = mapped_column(Enum(SubmissionKind, name="submission_kind"))
    language: Mapped[str] = mapped_column(String(10))
    source: Mapped[str] = mapped_column(Text)
    status: Mapped[SubmissionStatus] = mapped_column(
        Enum(SubmissionStatus, name="submission_status"), default=SubmissionStatus.queued
    )
    # Hidden tests only: these give the marks
    passed: Mapped[int | None] = mapped_column(Integer)
    total: Mapped[int | None] = mapped_column(Integer)
    compile_output: Mapped[str | None] = mapped_column(Text)
    error: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    graded_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    variant: Mapped[Variant] = relationship()
    results: Mapped[list["JudgeResult"]] = relationship(
        back_populates="submission",
        cascade="all, delete-orphan",
        order_by="JudgeResult.test_case_id",
    )

    @property
    def marks(self) -> float | None:
        """Out of 10: the share of hidden tests passed."""
        if self.passed is None or not self.total:
            return None
        return round(10 * self.passed / self.total, 2)


class Verdict(enum.StrEnum):
    passed = "passed"
    wrong_answer = "wrong_answer"
    time_limit = "time_limit"
    memory_limit = "memory_limit"
    output_limit = "output_limit"
    runtime_error = "runtime_error"


class JudgeResult(Base):
    """How one submission did on one test."""

    __tablename__ = "judge_results"

    id: Mapped[int] = mapped_column(primary_key=True)
    submission_id: Mapped[int] = mapped_column(
        ForeignKey("submissions.id", ondelete="CASCADE"), index=True
    )
    test_case_id: Mapped[int] = mapped_column(ForeignKey("test_cases.id", ondelete="CASCADE"))
    verdict: Mapped[Verdict] = mapped_column(Enum(Verdict, name="verdict"))
    time_ms: Mapped[int] = mapped_column(Integer)
    memory_kb: Mapped[int] = mapped_column(Integer)
    # The start of what the program printed, for the teacher's review page
    output: Mapped[str] = mapped_column(Text)
    stderr: Mapped[str] = mapped_column(Text)

    submission: Mapped[Submission] = relationship(back_populates="results")
    test_case: Mapped[TestCase] = relationship()


class JobKind(enum.StrEnum):
    grade = "grade"


class JobStatus(enum.StrEnum):
    pending = "pending"
    running = "running"
    done = "done"
    failed = "failed"


class Job(Base):
    """Slow work for the background worker (app/worker.py), kept in the database so nothing is
    lost when a laptop restarts mid-exam."""

    __tablename__ = "jobs"

    id: Mapped[int] = mapped_column(primary_key=True)
    kind: Mapped[JobKind] = mapped_column(Enum(JobKind, name="job_kind"))
    # The row the job works on, e.g. the submission to grade
    subject_id: Mapped[int] = mapped_column(Integer)
    status: Mapped[JobStatus] = mapped_column(
        Enum(JobStatus, name="job_status"), default=JobStatus.pending, index=True
    )
    attempts: Mapped[int] = mapped_column(Integer, default=0)
    # Set in Python rather than by the database, so tests on SQLite compare times the same way
    run_after: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    error: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
