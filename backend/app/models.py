"""Database tables. The full list is in docs/architecture.md; each one is added with the
feature that needs it, through an Alembic migration."""

import enum
from datetime import UTC, datetime

from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
    Enum,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
    true,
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
    # Raised when the password is reset, which signs out every login made with the old one
    token_version: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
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

    # The teacher's own viva questions, asked when the language model can't write them in time:
    # a list of {"question": ..., "answer": ...}, the answer being what a good reply covers
    viva_fallbacks: Mapped[list[dict]] = mapped_column(JSON, default=list, server_default="[]")

    # How a program's output is compared with the expected one (see app/grading.py):
    # "exact" words and numbers, numbers "close" to within the tolerance, or numbers "at_least"
    # the expected ones (a model's accuracy, say), less the tolerance
    checker: Mapped[str] = mapped_column(String(10), default="exact", server_default="exact")
    tolerance: Mapped[float] = mapped_column(Float, default=0, server_default="0")

    variants: Mapped[list["Variant"]] = relationship(
        back_populates="problem", cascade="all, delete-orphan", order_by="Variant.number"
    )
    files: Mapped[list["DataFile"]] = relationship(
        back_populates="problem", cascade="all, delete-orphan", order_by="DataFile.name"
    )

    @property
    def original(self) -> "Variant":
        return self.variants[0]

    @property
    def data(self) -> dict[str, str]:
        """The data files by name, as every run of every version gets them."""
        return {file.name: file.content for file in self.files}


class DataFile(Base):
    """A file a problem's programs read, such as a CSV dataset for an ML lab. Every version of
    the problem shares it, and it sits next to the program on every run."""

    __tablename__ = "data_files"
    __table_args__ = (UniqueConstraint("problem_id", "name"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    problem_id: Mapped[int] = mapped_column(ForeignKey("problems.id", ondelete="CASCADE"))
    name: Mapped[str] = mapped_column(String(100))
    content: Mapped[str] = mapped_column(Text)

    problem: Mapped[Problem] = relationship(back_populates="files")


class Variant(Base):
    """One version of a problem: a statement, a reference solution and its own tests.
    Number 0 is the teacher's original; other versions are numbered from 1 (V1, V2, ...)."""

    __tablename__ = "variants"
    __table_args__ = (UniqueConstraint("problem_id", "number"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    problem_id: Mapped[int] = mapped_column(ForeignKey("problems.id", ondelete="CASCADE"))
    number: Mapped[int] = mapped_column(Integer)
    # Generated variants get their own title; without one, students see the problem's
    title: Mapped[str | None] = mapped_column(String(200))
    statement: Mapped[str] = mapped_column(Text)
    solution: Mapped[str] = mapped_column(Text)
    solution_language: Mapped[str] = mapped_column(String(10))
    # Only approved variants go to students. A teacher's own are approved from the start;
    # generated ones wait for the teacher to read them.
    approved: Mapped[bool] = mapped_column(Boolean, default=True, server_default=true())
    # Spare inputs for the viva's "what does your code print" question. No student sees one
    # before handing in, and none needs an expected output: the answer is whatever that
    # student's own code prints for it (see app/viva.py).
    viva_inputs: Mapped[list[str]] = mapped_column(JSON, default=list, server_default="[]")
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
    sample_run = "sample_run"  # a student trying their code on the sample tests only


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
    # Empty for checks the system runs by itself, such as on a generated variant
    user_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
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
    detection: Mapped["DetectorScore | None"] = relationship(
        back_populates="submission", cascade="all, delete-orphan"
    )
    results: Mapped[list["JudgeResult"]] = relationship(
        back_populates="submission",
        cascade="all, delete-orphan",
        order_by="JudgeResult.test_case_id",
    )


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
    generate_variant = "generate_variant"  # subject: the problem
    viva_questions = "viva_questions"  # subject: the exam session
    score_viva = "score_viva"  # subject: the exam session
    transcribe = "transcribe"  # subject: the viva question with a spoken answer
    copy_check = "copy_check"  # subject: the exam's copy check
    detect = "detect"  # subject: the answer (submission) the AI-code detector scores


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


class Exam(Base):
    """A timed lab exam of one to four questions, like a real practical paper. Each seated
    student gets, for every question, the version their seat picks (see app/exams.py), so
    neighbours never share one."""

    __tablename__ = "exams"

    id: Mapped[int] = mapped_column(primary_key=True)
    title: Mapped[str] = mapped_column(String(200))
    duration_minutes: Mapped[int] = mapped_column(Integer)
    # The languages students may answer in. An SQL question is answered in SQL; the others
    # in any of the rest
    languages: Mapped[list[str]] = mapped_column(JSON)
    # The lab's seat grid: rows are lettered from A at the front, seats numbered from 1
    rows: Mapped[int] = mapped_column(Integer)
    cols: Mapped[int] = mapped_column(Integer)
    created_by: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    # Set when the teacher starts the exam; the server's clock is the only one that counts
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    ends_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # What the viva is worth; 0 means no viva. Each question has its own test marks
    viva_marks: Mapped[int] = mapped_column(Integer, default=10, server_default="10")

    questions: Mapped[list["ExamQuestion"]] = relationship(
        back_populates="exam", cascade="all, delete-orphan", order_by="ExamQuestion.position"
    )
    sessions: Mapped[list["ExamSession"]] = relationship(
        back_populates="exam",
        cascade="all, delete-orphan",
        order_by="[ExamSession.seat_row, ExamSession.seat_col]",
    )

    @property
    def test_marks(self) -> int:
        """What the hidden tests of all the questions are worth together."""
        return sum(question.marks for question in self.questions)


class ExamQuestion(Base):
    """One question of an exam: a problem, what its hidden tests are worth, and where its
    versions start along the seats."""

    __tablename__ = "exam_questions"
    __table_args__ = (UniqueConstraint("exam_id", "position"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    exam_id: Mapped[int] = mapped_column(ForeignKey("exams.id", ondelete="CASCADE"), index=True)
    # 0 for Q1, 1 for Q2, and so on
    position: Mapped[int] = mapped_column(Integer)
    # An exam keeps its problems: a problem can't be deleted while an exam uses it
    problem_id: Mapped[int] = mapped_column(ForeignKey("problems.id", ondelete="RESTRICT"))
    marks: Mapped[int] = mapped_column(Integer, default=10)
    # Shifts which version the first seat gets, chosen at random per question
    variant_offset: Mapped[int] = mapped_column(Integer)

    exam: Mapped[Exam] = relationship(back_populates="questions")
    problem: Mapped[Problem] = relationship()

    @property
    def label(self) -> str:
        return f"Q{self.position + 1}"


class SessionState(enum.StrEnum):
    not_started = "not_started"
    coding = "coding"
    submitted = "submitted"
    viva = "viva"
    scored = "scored"
    finalised = "finalised"  # the teacher signed off the marks


class ExamSession(Base):
    """One student in one exam: their seat, where they are in the exam, their deadline and
    their answers. Kept in the database so a refresh, a crashed laptop or a server restart
    picks up exactly where the student was."""

    __tablename__ = "exam_sessions"
    __table_args__ = (
        UniqueConstraint("exam_id", "student_id"),
        UniqueConstraint("exam_id", "seat_row", "seat_col"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    exam_id: Mapped[int] = mapped_column(ForeignKey("exams.id", ondelete="CASCADE"), index=True)
    student_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    seat_row: Mapped[int] = mapped_column(Integer)
    seat_col: Mapped[int] = mapped_column(Integer)
    state: Mapped[SessionState] = mapped_column(
        Enum(SessionState, name="session_state"), default=SessionState.not_started
    )
    # The exam's end, plus any extra time the teacher gave this student
    deadline: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), index=True)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    submitted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # Submitted by the server at the deadline rather than by the student
    auto_submitted: Mapped[bool] = mapped_column(Boolean, default=False)
    # The last autosave of any answer
    saved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # When the viva questions were ready, and when the student finished answering
    viva_ready_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    viva_finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # Set when the teacher signs off
    final_marks: Mapped[float | None] = mapped_column(Float)
    finalised_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    exam: Mapped[Exam] = relationship(back_populates="sessions")
    student: Mapped[User] = relationship()
    # One per question, made in question order when the student is seated
    answers: Mapped[list["Answer"]] = relationship(
        back_populates="session", cascade="all, delete-orphan", order_by="Answer.id"
    )
    viva: Mapped[list["VivaQuestion"]] = relationship(
        back_populates="session", cascade="all, delete-orphan", order_by="VivaQuestion.position"
    )

    @property
    def handed_in(self) -> list["Answer"]:
        """The answers with code handed in, in question order."""
        return [answer for answer in self.answers if answer.submission is not None]


class Answer(Base):
    """A student's answer to one question: the version their seat got, the code they last
    saved, and, once handed in, the graded submission."""

    __tablename__ = "answers"
    __table_args__ = (UniqueConstraint("session_id", "question_id"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    session_id: Mapped[int] = mapped_column(
        ForeignKey("exam_sessions.id", ondelete="CASCADE"), index=True
    )
    question_id: Mapped[int] = mapped_column(ForeignKey("exam_questions.id", ondelete="CASCADE"))
    variant_id: Mapped[int] = mapped_column(ForeignKey("variants.id", ondelete="RESTRICT"))
    language: Mapped[str | None] = mapped_column(String(10))
    code: Mapped[str | None] = mapped_column(Text)
    saved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # The graded answer; empty if the student handed in no code for this question
    submission_id: Mapped[int | None] = mapped_column(
        ForeignKey("submissions.id", ondelete="SET NULL")
    )
    # Hidden-test marks the teacher set instead of the sandbox's, out of the question's marks
    test_override: Mapped[float | None] = mapped_column(Float)

    session: Mapped[ExamSession] = relationship(back_populates="answers")
    question: Mapped[ExamQuestion] = relationship()
    variant: Mapped[Variant] = relationship()
    submission: Mapped[Submission | None] = relationship()


class CodeSnapshot(Base):
    """Each autosave that changed the code, so the teacher can see how an answer grew."""

    __tablename__ = "code_snapshots"

    id: Mapped[int] = mapped_column(primary_key=True)
    answer_id: Mapped[int] = mapped_column(ForeignKey("answers.id", ondelete="CASCADE"), index=True)
    language: Mapped[str] = mapped_column(String(10))
    code: Mapped[str] = mapped_column(Text)
    saved_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class IntegrityEvent(Base):
    """Something the exam page noticed, such as leaving the tab or pasting. Shown to the
    teacher as a hint; it never changes marks."""

    __tablename__ = "integrity_events"

    id: Mapped[int] = mapped_column(primary_key=True)
    session_id: Mapped[int] = mapped_column(
        ForeignKey("exam_sessions.id", ondelete="CASCADE"), index=True
    )
    kind: Mapped[str] = mapped_column(String(30))
    # How many characters were pasted, for paste events
    chars: Mapped[int | None] = mapped_column(Integer)
    detail: Mapped[str | None] = mapped_column(String(500))
    # By the student's clock, which can be off; received_at is the server's
    happened_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    received_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class VariantAttempt(Base):
    """One variant the LLM proposed and whether the checks kept it. The report's numbers on
    how often generation works, and why it fails, come from here."""

    __tablename__ = "variant_attempts"

    id: Mapped[int] = mapped_column(primary_key=True)
    problem_id: Mapped[int] = mapped_column(
        ForeignKey("problems.id", ondelete="CASCADE"), index=True
    )
    # The variant it became, if it was kept
    variant_id: Mapped[int | None] = mapped_column(ForeignKey("variants.id", ondelete="SET NULL"))
    accepted: Mapped[bool] = mapped_column(Boolean)
    # Why it was thrown away
    reason: Mapped[str | None] = mapped_column(Text)
    # Size of its solution (lizard's token count and cyclomatic complexity), when it had one
    tokens: Mapped[int | None] = mapped_column(Integer)
    complexity: Mapped[int | None] = mapped_column(Integer)
    seconds: Mapped[float] = mapped_column(Float)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class VivaKind(enum.StrEnum):
    explain = "explain"  # explain a part of your code
    modify = "modify"  # how would you change it to ...
    predict = "predict"  # what does your code print for this input; checked by the sandbox
    fallback = "fallback"  # the teacher's own question, when the model couldn't write any


class ScoredBy(enum.StrEnum):
    sandbox = "sandbox"
    model = "model"
    teacher = "teacher"
    # Nothing to score: the student gave no answer
    none = "none"


class VivaQuestion(Base):
    """One viva question on a student's own code, their answer and its score (0 to 2)."""

    __tablename__ = "viva_questions"
    __table_args__ = (UniqueConstraint("session_id", "position"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    session_id: Mapped[int] = mapped_column(
        ForeignKey("exam_sessions.id", ondelete="CASCADE"), index=True
    )
    position: Mapped[int] = mapped_column(Integer)
    # Which of the student's answers it is about; the three questions are spread over them
    about_id: Mapped[int | None] = mapped_column(ForeignKey("answers.id", ondelete="CASCADE"))
    kind: Mapped[VivaKind] = mapped_column(Enum(VivaKind, name="viva_kind"))
    question: Mapped[str] = mapped_column(Text)
    # For predict questions, the input the student's code is run on
    input: Mapped[str | None] = mapped_column(Text)
    # What a good answer covers; for predict questions, what the student's code really printed.
    # Never shown to the student.
    expected: Mapped[str | None] = mapped_column(Text)
    answer: Mapped[str | None] = mapped_column(Text)
    # "typed" or "voice"
    answer_mode: Mapped[str | None] = mapped_column(String(10))
    # For spoken answers: "pending" while Whisper writes it down, then "done", or "failed" if
    # nothing could be made out (the student then types it)
    transcript: Mapped[str | None] = mapped_column(String(10))
    # The recording, until it has been transcribed (see app/speech.py)
    audio_file: Mapped[str | None] = mapped_column(String(100))
    answered_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    score: Mapped[float | None] = mapped_column(Float)
    scored_by: Mapped[ScoredBy | None] = mapped_column(Enum(ScoredBy, name="scored_by"))
    # Why the model (or the teacher) gave that score
    reason: Mapped[str | None] = mapped_column(Text)
    # The model couldn't score it, so the teacher must
    needs_review: Mapped[bool] = mapped_column(Boolean, default=False)

    session: Mapped[ExamSession] = relationship(back_populates="viva")
    about: Mapped[Answer | None] = relationship()


class ScoreChange(Base):
    """The audit log: every mark a teacher changed or signed off, with who, when and why."""

    __tablename__ = "score_changes"

    id: Mapped[int] = mapped_column(primary_key=True)
    session_id: Mapped[int] = mapped_column(
        ForeignKey("exam_sessions.id", ondelete="CASCADE"), index=True
    )
    # "viva" (one question's score), "tests", "final" or "reopened"
    what: Mapped[str] = mapped_column(String(20))
    question_id: Mapped[int | None] = mapped_column(
        ForeignKey("viva_questions.id", ondelete="SET NULL")
    )
    # For "tests": which answer's test marks
    answer_id: Mapped[int | None] = mapped_column(ForeignKey("answers.id", ondelete="SET NULL"))
    old: Mapped[float | None] = mapped_column(Float)
    new: Mapped[float | None] = mapped_column(Float)
    reason: Mapped[str] = mapped_column(Text)
    changed_by: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    changed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class CopyCheckStatus(enum.StrEnum):
    pending = "pending"
    running = "running"
    done = "done"
    failed = "failed"


class CopyCheck(Base):
    """JPlag's comparison of every pair of answers handed in to the same question of an exam
    (see app/copycheck.py). One per exam: running it again replaces the pairs."""

    __tablename__ = "copy_checks"

    id: Mapped[int] = mapped_column(primary_key=True)
    exam_id: Mapped[int] = mapped_column(
        ForeignKey("exams.id", ondelete="CASCADE"), unique=True, index=True
    )
    status: Mapped[CopyCheckStatus] = mapped_column(
        Enum(CopyCheckStatus, name="copy_check_status"), default=CopyCheckStatus.pending
    )
    # How many answers were compared, and those that couldn't be: [{"answer_id", "reason"}]
    answers: Mapped[int] = mapped_column(Integer, default=0)
    skipped: Mapped[list[dict]] = mapped_column(JSON, default=list)
    error: Mapped[str | None] = mapped_column(Text)
    queued_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    pairs: Mapped[list["SimilarityPair"]] = relationship(
        back_populates="check",
        cascade="all, delete-orphan",
        order_by="[SimilarityPair.similarity.desc(), SimilarityPair.id]",
    )


class SimilarityPair(Base):
    """Two answers to the same question that JPlag found alike. A hint for the teacher to
    read; it never changes marks."""

    __tablename__ = "similarity_pairs"

    id: Mapped[int] = mapped_column(primary_key=True)
    check_id: Mapped[int] = mapped_column(
        ForeignKey("copy_checks.id", ondelete="CASCADE"), index=True
    )
    first_id: Mapped[int] = mapped_column(ForeignKey("answers.id", ondelete="CASCADE"))
    second_id: Mapped[int] = mapped_column(ForeignKey("answers.id", ondelete="CASCADE"))
    # JPlag's average similarity (the share of both answers that matches), 0 to 1, and the
    # larger of the two one-sided shares, which is high when a short answer sits in a long one
    similarity: Mapped[float] = mapped_column(Float)
    max_similarity: Mapped[float] = mapped_column(Float)
    # The matching sections as line ranges, 1-based and inclusive:
    # [[first_start, first_end, second_start, second_end], ...]
    matches: Mapped[list[list[int]]] = mapped_column(JSON, default=list)

    check: Mapped[CopyCheck] = relationship(back_populates="pairs")
    first: Mapped[Answer] = relationship(foreign_keys=[first_id])
    second: Mapped[Answer] = relationship(foreign_keys=[second_id])


class DetectorScore(Base):
    """The AI-code detector's view of one answer (see app/detector.py): the calibrated chance
    it was written by an AI. A hint for the teacher and the viva; it never changes marks."""

    __tablename__ = "detector_scores"

    id: Mapped[int] = mapped_column(primary_key=True)
    submission_id: Mapped[int] = mapped_column(
        ForeignKey("submissions.id", ondelete="CASCADE"), unique=True, index=True
    )
    # 0 to 1, and the threshold the model came with (set for at most 5 % false flags)
    score: Mapped[float] = mapped_column(Float)
    threshold: Mapped[float] = mapped_column(Float)
    # Which model gave it, so scores from a retrained model can be told apart
    model: Mapped[str] = mapped_column(String(100))
    scored_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    submission: Mapped[Submission] = relationship(back_populates="detection")

    @property
    def flagged(self) -> bool:
        return self.score >= self.threshold
