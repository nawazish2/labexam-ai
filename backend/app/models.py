"""Database tables. The full list of 17 is in docs/architecture.md; each one is added with the
feature that needs it, through an Alembic migration."""

import enum
from datetime import datetime

from sqlalchemy import DateTime, Enum, ForeignKey, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base


class Role(enum.StrEnum):
    teacher = "teacher"
    student = "student"


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(120))
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    role: Mapped[Role] = mapped_column(Enum(Role, name="user_role"))
    password_hash: Mapped[str] = mapped_column(String(255))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class Problem(Base):
    __tablename__ = "problems"

    id: Mapped[int] = mapped_column(primary_key=True)
    title: Mapped[str] = mapped_column(String(200))
    statement: Mapped[str] = mapped_column(Text)
    time_limit_ms: Mapped[int] = mapped_column(default=2000)
    memory_limit_mb: Mapped[int] = mapped_column(default=256)


class TestCase(Base):
    __tablename__ = "test_cases"
    __test__ = False  # not a pytest class

    id: Mapped[int] = mapped_column(primary_key=True)
    problem_id: Mapped[int] = mapped_column(ForeignKey("problems.id"), index=True)
    position: Mapped[int]
    stdin: Mapped[str] = mapped_column(Text)
    expected_stdout: Mapped[str] = mapped_column(Text)
    # Sample tests show in full to the student; hidden tests show only pass or fail
    is_sample: Mapped[bool] = mapped_column(default=False)


class Submission(Base):
    __tablename__ = "submissions"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    problem_id: Mapped[int] = mapped_column(ForeignKey("problems.id"), index=True)
    language: Mapped[str] = mapped_column(String(10))
    source: Mapped[str] = mapped_column(Text)
    # 0 to 100; null until graded
    marks: Mapped[int | None]
    tests_passed: Mapped[int | None]
    tests_total: Mapped[int | None]
    compile_error: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class JudgeResult(Base):
    __tablename__ = "judge_results"

    id: Mapped[int] = mapped_column(primary_key=True)
    submission_id: Mapped[int] = mapped_column(ForeignKey("submissions.id"), index=True)
    test_case_id: Mapped[int] = mapped_column(ForeignKey("test_cases.id"))
    status: Mapped[str] = mapped_column(String(40))  # go-judge's status
    time_ms: Mapped[int]
    memory_kb: Mapped[int]
    stdout: Mapped[str] = mapped_column(Text)
    passed: Mapped[bool]


class JobStatus(enum.StrEnum):
    pending = "pending"
    running = "running"
    done = "done"
    failed = "failed"


class Job(Base):
    __tablename__ = "jobs"

    id: Mapped[int] = mapped_column(primary_key=True)
    kind: Mapped[str] = mapped_column(String(20))  # "grade" now; "detect" and "viva" later
    ref_id: Mapped[int]  # the submission id
    status: Mapped[JobStatus] = mapped_column(Enum(JobStatus, name="job_status"))
    error: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
