from datetime import timedelta

import pytest
from sqlalchemy import select

from app import exams
from app.grading import grade, submit
from app.models import (
    CodeSnapshot,
    Exam,
    ExamQuestion,
    ExamSession,
    Job,
    JobKind,
    SessionState,
    SubmissionKind,
    Variant,
    utcnow,
)
from tests.fakes import FakeSandbox


@pytest.mark.parametrize(
    ("label", "seat"),
    [("A1", (0, 0)), ("c4", (2, 3)), (" Z 20 ", (25, 19)), ("C 0", (2, -1))],
)
def test_seat_labels(label, seat):
    assert exams.parse_seat(label) == seat
    if seat[1] >= 0:
        assert exams.seat_label(*seat) == label.replace(" ", "").upper()


@pytest.mark.parametrize("label", ["", "4C", "CC4", "C123", "Ä1"])
def test_things_that_arent_seats(label):
    assert exams.parse_seat(label) is None


def neighbours(row: int, col: int, rows: int, cols: int, diagonal: bool):
    steps = [(0, 1), (1, 0), (0, -1), (-1, 0)]
    if diagonal:
        steps += [(1, 1), (1, -1), (-1, 1), (-1, -1)]
    for dr, dc in steps:
        if 0 <= row + dr < rows and 0 <= col + dc < cols:
            yield row + dr, col + dc


@pytest.mark.parametrize("pool_size", range(2, 16))
@pytest.mark.parametrize("offset", [0, 7])
def test_neighbours_never_share_a_variant(pool_size, offset):
    pool = [Variant(number=number) for number in range(pool_size)]
    rows, cols = 6, 8
    grid = {
        (row, col): exams.variant_for_seat(row, col, pool, offset)
        for row in range(rows)
        for col in range(cols)
    }
    # Four or more variants keep all eight neighbours apart; fewer keep the four beside
    diagonal = pool_size >= 4
    for (row, col), variant in grid.items():
        for seat in neighbours(row, col, rows, cols, diagonal):
            assert grid[seat] is not variant, f"{exams.seat_label(row, col)} and {seat}"
    # And every variant is used about as often as any other
    uses = [list(grid.values()).count(variant) for variant in pool]
    assert max(uses) - min(uses) <= rows


def test_only_variants_whose_solution_passes_go_to_students(sqlite_db, pool_problem, teacher):
    broken = pool_problem.variants[2]
    broken.tests[1].expected_output = "wrong\n"
    sqlite_db.commit()

    check = submit(sqlite_db, broken, teacher, SubmissionKind.solution_check, "python", "")
    sqlite_db.commit()
    grade(sqlite_db, check.id, FakeSandbox())

    pool = exams.variant_pool(sqlite_db, pool_problem)

    assert [variant.number for variant in pool] == [0, 1, 3, 4]


@pytest.fixture
def exam(sqlite_db, pool_problem, students):
    exam = Exam(
        title="DS Lab: Practical Exam 1",
        questions=[ExamQuestion(position=0, problem=pool_problem, marks=10, variant_offset=0)],
        duration_minutes=90,
        languages=["cpp", "python"],
        rows=2,
        cols=2,
    )
    pool = exams.variant_pool(sqlite_db, pool_problem)
    for n, student in enumerate(students):
        row, col = divmod(n, 2)
        session = ExamSession(student=student, seat_row=row, seat_col=col)
        session.answers = exams.answers_for_seat(session, exam.questions, [pool])
        exam.sessions.append(session)
    sqlite_db.add(exam)
    sqlite_db.commit()
    return exam


def test_the_clock(sqlite_db, exam):
    now = utcnow()
    assert exams.status(exam, now) == "draft"

    exams.start(exam, now)
    assert exam.ends_at == now + timedelta(minutes=90)
    assert {session.deadline for session in exam.sessions} == {exam.ends_at}
    assert exams.status(exam, now) == "live"

    # Extra time for one student keeps the exam live after everyone else's time is up
    exams.extend(exam.sessions[:1], 10, now)
    assert exams.status(exam, now + timedelta(minutes=95)) == "live"
    assert exams.status(exam, now + timedelta(minutes=101)) == "ended"

    # Extra time after the deadline has passed counts from now, so it is really given
    late = now + timedelta(minutes=120)
    exams.extend(exam.sessions[1:2], 5, late)
    assert exams.as_utc(exam.sessions[1].deadline) == late + timedelta(minutes=5)

    exams.end_now(exam, now + timedelta(minutes=30))
    assert exams.status(exam, now + timedelta(minutes=30)) == "ended"


def test_code_can_be_saved_until_the_deadline_plus_a_little_grace(exam):
    now = utcnow()
    exams.start(exam, now)
    session = exam.sessions[0]
    session.state = SessionState.coding

    assert exams.still_open(session, now + timedelta(minutes=90))
    assert exams.still_open(session, now + timedelta(minutes=90) + exams.GRACE)
    assert not exams.still_open(session, now + timedelta(minutes=90, seconds=16))


def test_only_changed_code_is_kept_as_a_snapshot(sqlite_db, exam):
    [answer] = exam.sessions[0].answers
    for code in ["a", "ab", "ab", "abc"]:
        exams.save_code(sqlite_db, answer, "python", code, utcnow())
    exams.save_code(sqlite_db, answer, "cpp", "abc", utcnow())
    sqlite_db.commit()

    snapshots = sqlite_db.scalars(select(CodeSnapshot).order_by(CodeSnapshot.id)).all()
    assert [(s.language, s.code) for s in snapshots] == [
        ("python", "a"),
        ("python", "ab"),
        ("python", "abc"),
        ("cpp", "abc"),
    ]
    assert answer.code == "abc"


def test_the_deadline_hands_in_whoever_is_still_coding(sqlite_db, exam):
    now = utcnow()
    exams.start(exam, now - timedelta(minutes=100))
    coding, empty, absent, done = exam.sessions
    for session in (coding, empty, done):
        session.state = SessionState.coding
    exams.save_code(sqlite_db, coding.answers[0], "python", "print(1)", now)
    exams.save_code(sqlite_db, empty.answers[0], "python", "  \n", now)
    exams.hand_in(sqlite_db, done, now)
    sqlite_db.commit()
    graded_before = sqlite_db.scalars(select(Job)).all()

    assert exams.submit_overdue(sqlite_db, now) == 2

    assert (coding.state, coding.auto_submitted) == (SessionState.submitted, True)
    assert coding.answers[0].submission.kind == SubmissionKind.answer
    assert coding.answers[0].submission.source == "print(1)"
    # Nothing typed: handed in as no answer, so there is no viva either
    assert (empty.state, empty.answers[0].submission) == (SessionState.scored, None)
    # Never started: left for the teacher to see as absent
    assert absent.state == SessionState.not_started
    assert done.auto_submitted is False
    # Grading, viva questions and the detector for the one answer handed in
    added = sqlite_db.scalars(select(Job.kind).where(Job.id > graded_before[-1].id)).all()
    assert sorted(added) == [JobKind.detect, JobKind.grade, JobKind.viva_questions]
    assert exams.submit_overdue(sqlite_db, now) == 0


def test_nobody_is_handed_in_before_the_grace_is_over(sqlite_db, exam):
    now = utcnow()
    exams.start(exam, now - timedelta(minutes=90, seconds=10))
    exam.sessions[0].state = SessionState.coding
    sqlite_db.commit()

    assert exams.submit_overdue(sqlite_db, now) == 0
    assert exams.submit_overdue(sqlite_db, now + timedelta(seconds=6)) == 1
