"""The viva on the student's own code, which is what shows whether they understand it.

When a student hands in code, the worker's AI lane asks the model for three questions on that
code: explain a part of it, say how they would change it, and predict what it prints for a new
input. The sandbox runs the student's code on that input, so the third answer is checked
exactly rather than by the model. If the model fails, or is too slow while the student waits,
the teacher's own fallback questions (or general ones) are asked instead, with a predict
question on a sample input that still goes through the sandbox.

When the student finishes, the worker scores each answer from 0 to 2: predict answers against
the real output, the rest by the model with a rubric. An answer the model can't score is left
for the teacher. The teacher can change any score, and every change is logged (ScoreChange).
Marks are out of the exam's test_marks plus viva_marks; nothing else counts.
"""

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any, Literal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app import jobs
from app.jobs import JobFailed, TryLater
from app.llm import LLMClient
from app.models import (
    ExamSession,
    Job,
    JobKind,
    JobStatus,
    ScoredBy,
    SessionState,
    SubmissionStatus,
    VivaKind,
    VivaQuestion,
    utcnow,
)
from app.sandbox import SandboxClient, SandboxError

# How long a student waits for the model's questions before getting the fallback ones: a
# minute, plus time for each student ahead of them in the queue, up to MAX_WAIT. The model
# writes one student's questions at a time, so a class that hands in together forms a queue.
WAIT = timedelta(seconds=60)
WAIT_PER_STUDENT_AHEAD = timedelta(seconds=20)
MAX_WAIT = timedelta(minutes=4)
# The viva's clock: this long per question from when the questions appear, kept by the
# server. When it runs out the answers given so far are scored.
TIME_PER_QUESTION = timedelta(minutes=2)
# Room for an answer sent just before the end to arrive, as in the exam itself
GRACE = timedelta(seconds=15)
MAX_ANSWER = 4000
FULL_SCORE = 2
LANGUAGE_NAMES = {"c": "C", "cpp": "C++", "java": "Java", "python": "Python 3", "sql": "SQL"}
PREDICT_TEXT = "What exactly does your program print for this input?"
# When the teacher wrote none for the problem
GENERAL_FALLBACKS = [
    {
        "question": "Walk through your program step by step: what does each part do, and why "
        "did you write it that way?",
        "answer": "A correct, ordered account of how the code reads the input, processes it "
        "and prints the result, matching what the code actually does.",
    },
    {
        "question": "Which input would be the hardest for your program, and how does your "
        "code handle it?",
        "answer": "A real edge case for this problem (empty, smallest, largest or repeated "
        "values) and a correct account of what this code does with it.",
    },
    {
        "question": "How long does your program take as the input grows, and could it be made "
        "faster?",
        "answer": "The right time complexity of this code, with a reason, and a sensible "
        "improvement or a reason none is needed.",
    },
]

QUESTION_SCHEMA = {
    "type": "object",
    "properties": {
        part: {
            "type": "object",
            "properties": {"question": {"type": "string"}, extra: {"type": "string"}},
            "required": ["question", extra],
        }
        for part, extra in (("explain", "answer"), ("modify", "answer"), ("predict", "input"))
    },
    "required": ["explain", "modify", "predict"],
}

QUESTION_SYSTEM = """You are the examiner in a college programming lab viva. A student has \
just handed in the program below. Ask three short questions that only someone who wrote and \
understood this exact code can answer, so a student who copied it or got it from an AI tool \
is found out:

- explain: ask about one specific line, loop or condition in their code (quote it) and why \
it is there.
- modify: ask how they would change their code for a small new requirement, such as a \
different input limit or output format.
- predict: give a new, small input for their program (in the input format the problem \
describes) and ask what their program prints for it. Pick an input where tracing the code \
matters.

For explain and modify, also write what a good answer must cover, in one or two sentences. \
For predict, write only the input exactly as the program reads it; the real output is \
worked out by running the code. Speak to the student as "you". Each question must be \
answerable aloud in under a minute. Answer with JSON only."""

SCORE_SCHEMA = {
    "type": "object",
    "properties": {
        "score": {"type": "integer", "enum": [0, 1, 2]},
        "reason": {"type": "string"},
    },
    "required": ["score", "reason"],
}

SCORE_SYSTEM = """You score one answer in a college programming lab viva. You get the \
student's code, the question, what a good answer covers, and the student's answer, which may \
be a speech transcript with filler words and small transcription mistakes; ignore those, and \
ignore grammar and language.

Score:
2 = correct and specific to this code: the student clearly understands it.
1 = partly right, or right but vague, generic or missing an important point.
0 = wrong, empty, off topic, or only restates the question.

Don't reward length. Be fair: a short correct answer gets 2. Give the reason in one sentence \
the teacher can check. Answer with JSON only."""


@dataclass(frozen=True)
class Marks:
    """A student's marks so far. A part is None while it can't be worked out yet."""

    tests: float | None
    viva: float | None
    out_of: int

    @property
    def total(self) -> float | None:
        if self.tests is None or self.viva is None:
            return None
        return round(self.tests + self.viva, 2)


def has_viva(session: ExamSession) -> bool:
    """A student who handed in no code has nothing to be asked about."""
    return session.exam.viva_marks > 0 and session.submission is not None


def after_hand_in(db: Session, session: ExamSession) -> None:
    """Called when the code is handed in: queues the questions, or skips the viva."""
    if has_viva(session):
        jobs.enqueue(db, JobKind.viva_questions, session.id)
    else:
        session.state = SessionState.scored


def marks(session: ExamSession) -> Marks:
    exam = session.exam
    tests: float | None
    if session.test_override is not None:
        tests = session.test_override
    elif session.submission is None:
        tests = 0
    elif session.submission.status in (SubmissionStatus.graded, SubmissionStatus.compile_error):
        answer = session.submission
        tests = (
            round(exam.test_marks * (answer.passed or 0) / answer.total, 2) if answer.total else 0
        )
    else:
        tests = None  # still grading, or the sandbox failed and it needs a regrade
    viva: float | None
    if not has_viva(session):
        viva = 0
    elif session.viva and all(question.score is not None for question in session.viva):
        earned = sum(question.score for question in session.viva)
        viva = round(exam.viva_marks * earned / (FULL_SCORE * len(session.viva)), 2)
    else:
        viva = None
    return Marks(tests=tests, viva=viva, out_of=exam.test_marks + exam.viva_marks)


def ready(session: ExamSession, questions: list[VivaQuestion], now: datetime) -> None:
    for position, question in enumerate(questions):
        question.position = position
    session.viva = questions
    session.viva_ready_at = now
    session.state = SessionState.viva


def runs_cleanly(session: ExamSession, sandbox: SandboxClient, given: str) -> str | None:
    """What the student's code prints for this input, or None if it doesn't run cleanly."""
    answer = session.submission
    problem = session.variant.problem
    batch = sandbox.run_tests(
        answer.language,
        answer.source,
        [given],
        time_limit_ms=problem.time_limit_ms,
        memory_limit_mb=problem.memory_limit_mb,
        files=problem.data,
    )
    if batch.compile_error or not batch.runs[0].ok or not batch.runs[0].stdout.strip():
        return None
    return batch.runs[0].stdout


def predict_question(
    session: ExamSession, sandbox: SandboxClient, question: str | None, given: str | None
) -> VivaQuestion | None:
    """A predict question on one of the version's spare viva inputs, which the student has
    never seen. Without any (or if the code fails on them all) the model's input, then a
    sample input; None if the code doesn't run cleanly on any of them."""
    variant = session.variant
    spare = [] if variant.solution_language == "sql" else list(variant.viva_inputs or [])
    # Students with the same version start from different inputs
    turn = session.id % len(spare) if spare else 0
    candidates = [(PREDICT_TEXT, given) for given in spare[turn:] + spare[:turn]]
    candidates += [(question, given)] if question and given else []
    candidates += [(PREDICT_TEXT, test.input) for test in variant.tests if test.sample]
    for text, stdin in candidates:
        stdin = stdin if stdin.endswith("\n") else stdin + "\n"
        output = runs_cleanly(session, sandbox, stdin)
        if output is not None:
            return VivaQuestion(kind=VivaKind.predict, question=text, input=stdin, expected=output)
    return None


def fallback_questions(session: ExamSession, sandbox: SandboxClient) -> list[VivaQuestion]:
    """The teacher's questions (or general ones), with a predict question on a sample input
    when the code runs, three in all. Works with the sandbox down too, without the predict."""
    try:
        predict = predict_question(session, sandbox, None, None)
    except SandboxError:
        predict = None
    own = session.variant.problem.viva_fallbacks or GENERAL_FALLBACKS
    count = 3 - (predict is not None)
    questions = [
        VivaQuestion(kind=VivaKind.fallback, question=item["question"], expected=item["answer"])
        for item in (own + GENERAL_FALLBACKS)[:count]
    ]
    return [*questions, predict] if predict else questions


def fall_back(db: Session, session_id: int, sandbox: SandboxClient) -> bool:
    """Gives the student the fallback questions unless they already have questions. Returns
    whether it did."""
    session = db.get(ExamSession, session_id, with_for_update=True, populate_existing=True)
    if session is None or session.state != SessionState.submitted or session.viva:
        db.rollback()
        return False
    ready(session, fallback_questions(session, sandbox), utcnow())
    db.commit()
    return True


def text(value: Any, field: str, limit: int = 2000) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"the answer had no {field}")
    if len(value) > limit:
        raise ValueError(f"the {field} was longer than {limit} characters")
    return value.strip()


def question_prompt(session: ExamSession) -> str:
    answer = session.submission
    variant = session.variant
    return "\n".join(
        [
            f"Problem: {variant.title or variant.problem.title}",
            "",
            variant.statement,
            "",
            f"The student's program ({LANGUAGE_NAMES[answer.language]}):",
            answer.source,
        ]
    )


def write_questions(db: Session, session_id: int, sandbox: SandboxClient, llm: LLMClient) -> None:
    """The worker's job: the model's three questions on the student's code. LLMError and
    SandboxError are left to the worker, which tries again; JobFailed means fall back."""
    session = db.get(ExamSession, session_id)
    if session is None or session.state != SessionState.submitted or session.viva:
        return  # the fallback questions came first
    answer = llm.chat_json(
        QUESTION_SYSTEM, question_prompt(session), QUESTION_SCHEMA, temperature=0.4
    )
    try:
        if not isinstance(answer, dict) or not all(
            isinstance(answer.get(part), dict) for part in ("explain", "modify", "predict")
        ):
            raise ValueError("the answer didn't have the three questions")
        explain, modify, predict = (answer[part] for part in ("explain", "modify", "predict"))
        questions = [
            VivaQuestion(
                kind=VivaKind.explain,
                question=text(explain.get("question"), "explain question"),
                expected=text(explain.get("answer"), "explain answer"),
            ),
            VivaQuestion(
                kind=VivaKind.modify,
                question=text(modify.get("question"), "modify question"),
                expected=text(modify.get("answer"), "modify answer"),
            ),
        ]
        given = text(predict.get("input"), "predict input", 1000)
        asked = text(predict.get("question"), "predict question")
    except ValueError as error:
        raise JobFailed(f"The model's viva questions couldn't be used: {error}.") from error
    predict_q = predict_question(session, sandbox, asked, given)
    if predict_q is None:
        own = session.variant.problem.viva_fallbacks or GENERAL_FALLBACKS
        item = own[0]
        predict_q = VivaQuestion(
            kind=VivaKind.fallback, question=item["question"], expected=item["answer"]
        )
    db.refresh(session, with_for_update=True)
    if session.state != SessionState.submitted or session.viva:
        db.rollback()
        return
    ready(session, [*questions, predict_q], utcnow())
    db.commit()


def finish(db: Session, session: ExamSession, now: datetime) -> None:
    session.viva_finished_at = now
    jobs.enqueue(db, JobKind.score_viva, session.id)


def as_utc(moment: datetime) -> datetime:
    """SQLite, which the tests use, gives times back without a time zone; they are UTC."""
    return moment if moment.tzinfo else moment.replace(tzinfo=UTC)


def ahead(db: Session, session: ExamSession) -> int:
    """How many students' questions the model writes before this student's."""
    mine = db.scalar(
        select(func.max(Job.id)).where(
            Job.kind == JobKind.viva_questions, Job.subject_id == session.id
        )
    )
    if mine is None:
        return 0
    return db.scalar(
        select(func.count()).where(
            Job.kind == JobKind.viva_questions,
            Job.status.in_([JobStatus.pending, JobStatus.running]),
            Job.id < mine,
        )
    )


def waited_enough(db: Session, session: ExamSession, now: datetime) -> bool:
    """Whether to stop waiting for the model and ask the fallback questions."""
    allowed = min(MAX_WAIT, WAIT + WAIT_PER_STUDENT_AHEAD * ahead(db, session))
    return now - as_utc(session.submitted_at) > allowed


def deadline(session: ExamSession) -> datetime | None:
    """When the viva's time runs out, once the questions are there."""
    if session.viva_ready_at is None or not session.viva:
        return None
    return as_utc(session.viva_ready_at) + TIME_PER_QUESTION * len(session.viva)


def time_is_up(session: ExamSession, now: datetime) -> bool:
    ends = deadline(session)
    return ends is not None and now > ends + GRACE


def finish_overdue(db: Session, now: datetime | None = None) -> int:
    """Ends every viva whose time has run out; what was answered is scored. The worker runs
    this every few seconds; returns how many it ended."""
    now = now or utcnow()
    sessions = db.scalars(
        select(ExamSession)
        .where(
            ExamSession.state == SessionState.viva,
            ExamSession.viva_finished_at.is_(None),
            ExamSession.viva_ready_at < now - GRACE,
        )
        .with_for_update(skip_locked=True)
    ).all()
    ended = 0
    for session in sessions:
        if time_is_up(session, now):
            finish(db, session, now)
            ended += 1
    db.commit()
    return ended


# Words around the output itself in an answer like "It prints 15." or "the output is 1 2"
LEAD_IN = frozenset(
    [
        "it",
        "its",
        "my",
        "the",
        "a",
        "program",
        "code",
        "output",
        "outputs",
        "answer",
        "result",
        "prints",
        "print",
        "printed",
        "will",
        "would",
        "be",
        "is",
        "gives",
        "displays",
        "shows",
        "i",
        "think",
        "so",
        "that",
    ]
)
# Said between the parts of a spoken output: "3 and then 4", "1 comma 2", "5 new line 6"
JOINING = frozenset(
    ["and", "then", "comma", "space", "newline", "new", "line", "next", "followed", "by"]
)
PUNCTUATION = ".,;:!?\"'"
UNITS = "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen "
UNITS += "fifteen sixteen seventeen eighteen nineteen"
NUMBER_WORDS = {word: value for value, word in enumerate(UNITS.split())}
TENS = "twenty thirty forty fifty sixty seventy eighty ninety"
NUMBER_WORDS |= {word: 10 * value for value, word in enumerate(TENS.split(), start=2)}


def digits(words: list[str]) -> list[str]:
    """Number words as digits, the way a program prints them: "twenty five" is 25, "one two"
    stays 1 and 2, "minus three" is -3. Whisper writes most numbers as digits already; this
    covers the ones it spells out."""
    out: list[str] = []
    current: int | None = None
    negative = False

    def flush() -> None:
        nonlocal current, negative
        if current is not None:
            out.append(str(-current if negative else current))
        elif negative:
            out.append("minus")
        current, negative = None, False

    for word in words:
        value = NUMBER_WORDS.get(word)
        if value is None:
            if word == "hundred" and current is not None and 1 <= current <= 9:
                current *= 100
            elif word == "thousand" and current is not None and 1 <= current <= 999:
                current *= 1000
            elif word == "and" and current is not None and current >= 100:
                continue  # "one hundred and five"
            elif word in ("minus", "negative"):
                flush()
                negative = True
            else:
                flush()
                out.append(word)
        elif current is None:
            current = value
        elif 1 <= value <= 9 and current % 10 == 0 and current % 100 >= 20:
            current += value  # twenty + five
        elif value < 100 and current % 100 == 0 and current >= 100:
            current += value  # one hundred + five, two thousand + forty
        else:
            flush()
            current = value
    flush()
    return out


def spoken(text: str, keep: frozenset[str] = frozenset()) -> list[str]:
    """What was said, as a program would print it: lower case, no punctuation, numbers as
    digits, and without the words people say around and between the parts of an output
    (unless the output itself has them)."""
    words = [word.strip(PUNCTUATION).lower() for word in text.replace("-", " -").split()]
    words = digits([word.lstrip("-") if not word[1:2].isdigit() else word for word in words])
    return [word for word in words if word and (word in keep or word not in LEAD_IN | JOINING)]


def predicted(answer: str, output: str) -> bool:
    """Whether a typed answer is the real output and nothing else, apart from a lead-in such
    as "It prints". An answer that lists several guesses is not."""
    expected = output.split()
    if answer.split() == expected:
        return True
    said = [word.strip(PUNCTUATION) for word in answer.split()]
    return any(
        said[i : i + len(expected)] == expected
        and all(word.lower() in LEAD_IN for word in said[:i] + said[i + len(expected) :])
        for i in range(len(said) - len(expected) + 1)
    )


def mentions(answer: str, output: str) -> bool:
    """Whether the real output appears somewhere in the answer, among other words."""
    said = [word.strip(PUNCTUATION) for word in answer.split()]
    expected = output.split()
    return any(
        said[i : i + len(expected)] == expected for i in range(len(said) - len(expected) + 1)
    )


def prediction(answer: str, output: str, *, voice: bool) -> Literal["right", "wrong", "unsure"]:
    """How a predict answer compares with what the code printed. "unsure" goes to the teacher:
    a spoken answer that doesn't match (speech loses punctuation and line breaks, so a miss
    may be the transcript's), or a typed one that has the output among other guesses."""
    if predicted(answer, output):
        return "right"
    if voice:
        expected = spoken(output, keep=frozenset(output.lower().split()))
        heard = spoken(answer, keep=frozenset(expected))
        return "right" if heard == expected and expected else "unsure"
    return "unsure" if mentions(answer, output) else "wrong"


def score_prompt(question: VivaQuestion) -> str:
    answer = question.session.submission
    return "\n".join(
        [
            f"The student's program ({LANGUAGE_NAMES[answer.language]}):",
            answer.source,
            "",
            f"Question: {question.question}",
            f"A good answer covers: {question.expected}",
            f"Student's answer: {question.answer}",
        ]
    )


def needs_model(question: VivaQuestion) -> bool:
    return bool((question.answer or "").strip()) and question.kind != VivaKind.predict


def score_without_model(question: VivaQuestion) -> None:
    """Empty answers and predict answers, which never need the model."""
    if not (question.answer or "").strip():
        question.score, question.scored_by, question.reason = 0, ScoredBy.none, "No answer."
    else:
        result = prediction(
            question.answer, question.expected, voice=question.answer_mode == "voice"
        )
        if result == "unsure":
            # Neither clearly right nor clearly wrong: the teacher reads it
            question.needs_review = True
            question.reason = (
                "The answer doesn't exactly match what the code printed; score it yourself."
            )
            return
        question.score = FULL_SCORE if result == "right" else 0
        question.scored_by = ScoredBy.sandbox
        question.reason = (
            "Matches what the code printed."
            if result == "right"
            else "Doesn't match what the code printed."
        )


def score_one(question: VivaQuestion, llm: LLMClient) -> None:
    if not needs_model(question):
        score_without_model(question)
    else:
        result = llm.chat_json(SCORE_SYSTEM, score_prompt(question), SCORE_SCHEMA, temperature=0)
        score = result.get("score") if isinstance(result, dict) else None
        reason = result.get("reason") if isinstance(result, dict) else None
        if score not in (0, 1, 2) or not isinstance(reason, str) or not reason.strip():
            raise ValueError("the model's score wasn't 0, 1 or 2 with a reason")
        question.score, question.scored_by, question.reason = score, ScoredBy.model, reason.strip()


def score(db: Session, session_id: int, llm: LLMClient) -> None:
    """The worker's job: scores every answer not scored yet. An LLMError is left to the worker,
    which tries again and keeps the scores already saved."""
    session = db.get(ExamSession, session_id)
    if session is None or session.state != SessionState.viva:
        return
    if any(question.transcript == "pending" for question in session.viva):
        raise TryLater  # a spoken answer is still being written down
    # The ones that don't need the model first, so they are saved even if Ollama is down
    for question in sorted(session.viva, key=needs_model):
        if question.score is not None or question.needs_review:
            continue
        try:
            score_one(question, llm)
        except ValueError as error:
            question.needs_review = True
            question.reason = f"The model couldn't score this ({error}); score it yourself."
        db.commit()
    session.state = SessionState.scored
    db.commit()


def scoring_gave_up(db: Session, session_id: int, error: str) -> None:
    """Ollama stayed down: the teacher scores what is left from the answers."""
    session = db.get(ExamSession, session_id)
    if session is None or session.state != SessionState.viva:
        return
    for question in session.viva:
        if question.score is None and not needs_model(question):
            score_without_model(question)
        elif question.score is None:
            question.needs_review = True
            question.reason = f"Not scored: {error}"
    session.state = SessionState.scored
    db.commit()


def questions_gave_up(db: Session, session_id: int, error: str, *, sandbox: SandboxClient) -> None:
    fall_back(db, session_id, sandbox)
