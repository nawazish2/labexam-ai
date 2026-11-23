from sqlalchemy import func, select

from app import exams, seed
from app.auth import find_user
from app.models import (
    Answer,
    Exam,
    ExamQuestion,
    ExamSession,
    Job,
    Problem,
    Role,
    SessionState,
    User,
)
from app.security import verify_password
from tests.fakes import FakeSandbox


def count(db, model) -> int:
    return db.scalar(select(func.count()).select_from(model))


def test_load_seats_every_student_in_a_running_exam(sqlite_db):
    exam, password = seed.load(sqlite_db, 14, FakeSandbox())

    assert exams.status(exam, exams.as_utc(exam.started_at)) == "live"
    assert (exam.rows, exam.cols, exam.viva_marks) == (3, 6, 0)
    assert [s.state for s in exam.sessions] == [SessionState.not_started] * 14
    # Five variants, so neighbours on a bench and the bench behind never share one
    by_seat = {(s.seat_row, s.seat_col): s.answers[0].variant.number for s in exam.sessions}
    assert by_seat[(0, 0)] != by_seat[(0, 1)] != by_seat[(1, 1)]
    assert len(set(by_seat.values())) == 5
    student = find_user(sqlite_db, "LT014")
    assert student.role == Role.student
    assert verify_password(password, student.password_hash)
    assert verify_password(password, find_user(sqlite_db, seed.TEACHER_EMAIL).password_hash)
    # The solution checks ran here, so none is left for the worker to grade a second time
    assert count(sqlite_db, Job) == 0


def test_load_again_replaces_the_last_run(sqlite_db):
    seed.load(sqlite_db, 5, FakeSandbox())

    seed.load(sqlite_db, 3, FakeSandbox())

    assert (count(sqlite_db, Exam), count(sqlite_db, Problem)) == (1, 1)
    assert count(sqlite_db, User) == 4
    assert find_user(sqlite_db, "LT004") is None


def test_remove_leaves_real_accounts_alone(sqlite_db, teacher, students):
    seed.load(sqlite_db, 5, FakeSandbox())

    assert seed.remove(sqlite_db) == 6

    assert (count(sqlite_db, Exam), count(sqlite_db, Problem)) == (0, 0)
    assert count(sqlite_db, User) == 1 + len(students)


def test_cleanup_preserves_real_exams_and_problems_with_load_test_titles(
    sqlite_db,
    teacher,
    students,
    variant,
):
    seed.load(sqlite_db, 1, FakeSandbox())
    problem = variant.problem
    problem.title = seed.PROBLEM_TITLE
    exam = Exam(
        title=seed.EXAM_TITLE,
        questions=[ExamQuestion(position=0, problem=problem, marks=10, variant_offset=0)],
        created_by=teacher.id,
        duration_minutes=60,
        languages=["python"],
        rows=1,
        cols=1,
    )
    seat = ExamSession(student=students[0], seat_row=0, seat_col=0)
    seat.answers = [Answer(question=exam.questions[0], variant=variant)]
    exam.sessions.append(seat)
    sqlite_db.add(exam)
    sqlite_db.commit()
    exam_id, problem_id, seat_id = exam.id, problem.id, seat.id

    # Loading again starts by cleaning up; both commands must preserve real records.
    seed.load(sqlite_db, 1, FakeSandbox())
    seed.remove(sqlite_db)

    assert sqlite_db.get(Exam, exam_id) is not None
    assert sqlite_db.get(Problem, problem_id) is not None
    assert sqlite_db.get(ExamSession, seat_id) is not None
    assert count(sqlite_db, Exam) == 1
    assert count(sqlite_db, Problem) == 1


def test_cleanup_without_a_seeded_teacher_preserves_colliding_real_problem(sqlite_db, variant):
    problem_id = variant.problem.id
    variant.problem.title = seed.PROBLEM_TITLE
    sqlite_db.commit()

    assert seed.remove(sqlite_db) == 0
    assert sqlite_db.get(Problem, problem_id) is not None
