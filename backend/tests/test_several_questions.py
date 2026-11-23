"""Exams of several questions, like a real practical paper: each question has its own versions
and marks, the student answers them all and hands in once, and the viva is spread over the
answers."""

import pytest
from sqlalchemy import select

from app import copycheck, viva
from app.api.health import get_sandbox
from app.grading import grade, submit
from app.main import app
from app.models import (
    Answer,
    CodeSnapshot,
    Exam,
    ExamSession,
    Problem,
    Submission,
    SubmissionKind,
    TestCase,
    Variant,
    VivaKind,
)
from tests.fakes import FakeLLM, FakeSandbox, viva_questions

SUM = "a, b = map(int, input().split())\nprint(a + b)\n"
QUERY = "SELECT dept, SUM(salary) FROM staff GROUP BY dept;"


def pool(db, teacher, title: str, language: str = "python", versions: int = 5) -> Problem:
    """A problem with `versions` checked versions. Every test is an A + B sum, which the
    fake sandbox answers whatever the language."""
    variants = [
        Variant(
            number=number,
            statement=f"{title} V{number}",
            solution=SUM if language != "sql" else QUERY,
            solution_language=language,
            tests=[
                TestCase(
                    position=0,
                    input=f"{number} 1\n",
                    expected_output=f"{number + 1}\n",
                    sample=True,
                ),
                TestCase(position=1, input=f"{number} 2\n", expected_output=f"{number + 2}\n"),
            ],
        )
        for number in range(versions)
    ]
    problem = Problem(title=title, created_by=teacher.id, variants=variants)
    db.add(problem)
    db.flush()
    for variant in variants:
        check = submit(db, variant, teacher, SubmissionKind.solution_check, language, "x")
        db.commit()
        grade(db, check.id, FakeSandbox())
    return problem


@pytest.fixture
def problems(sqlite_db, teacher, pool_problem) -> list[Problem]:
    return [
        pool_problem,
        pool(sqlite_db, teacher, "Linked list"),
        pool(sqlite_db, teacher, "Graph search"),
    ]


def body(problems: list[Problem], **changes) -> dict:
    return {
        "title": "DS Lab: Practical",
        "questions": [{"problem_id": problem.id, "marks": 10} for problem in problems],
        "duration_minutes": 120,
        "languages": ["cpp", "python"],
        "rows": 2,
        "cols": 2,
        **changes,
    }


@pytest.fixture
def paper(as_teacher, problems, students) -> dict:
    exam = as_teacher.post("/api/exams", json=body(problems)).json()
    plan = {"students": [{"roll_no": student.roll_no} for student in students]}
    assert as_teacher.put(f"/api/exams/{exam['id']}/seats", json=plan).status_code == 200
    started = as_teacher.post(f"/api/exams/{exam['id']}/start")
    assert started.status_code == 200
    return started.json()


def session_of(db, exam_id: int, student) -> ExamSession:
    db.expire_all()
    return db.scalar(
        select(ExamSession).where(
            ExamSession.exam_id == exam_id, ExamSession.student_id == student.id
        )
    )


def test_an_exam_has_up_to_four_different_questions(as_teacher, problems, sqlite_db, teacher):
    exam = as_teacher.post("/api/exams", json=body(problems)).json()
    fourth = pool(sqlite_db, teacher, "Hashing")
    fifth = pool(sqlite_db, teacher, "Heaps")

    too_many = as_teacher.post("/api/exams", json=body([*problems, fourth, fifth]))
    repeated = as_teacher.post("/api/exams", json=body([problems[0], problems[0]]))
    none = as_teacher.post("/api/exams", json=body([]))

    assert [(q["position"], q["problem_title"]) for q in exam["questions"]] == [
        (0, "A + B"),
        (1, "Linked list"),
        (2, "Graph search"),
    ]
    assert exam["test_marks"] == 30
    assert {too_many.status_code, repeated.status_code, none.status_code} == {422}
    assert as_teacher.post("/api/exams", json=body([*problems, fourth])).status_code == 201


def test_each_question_gets_its_own_versions_and_neighbours_differ_on_each(paper):
    sessions = paper["sessions"]

    assert all(len(session["answers"]) == 3 for session in sessions)
    for position in range(3):
        # The four seats of a 2 by 2 room are all neighbours of each other
        versions = {session["answers"][position]["variant_number"] for session in sessions}
        assert len(versions) == 4, position


def test_the_student_answers_every_question_and_hands_in_once(sign_in, sqlite_db, students, paper):
    student = sign_in(students[0])
    path = f"/api/student/exams/{paper['id']}"
    student.post(f"{path}/start")

    view = student.get(path).json()
    student.put(f"{path}/code", json={"question": 0, "language": "python", "code": SUM})
    student.put(f"{path}/code", json={"question": 2, "language": "cpp", "code": "int main(){}"})
    missing = student.put(f"{path}/code", json={"question": 3, "language": "python", "code": "x"})
    run = student.post(f"{path}/runs", json={"question": 1, "language": "python", "code": SUM})
    handed = student.post(f"{path}/submit", json={"question": 1, "language": "python", "code": SUM})

    assert [answer["position"] for answer in view["answers"]] == [0, 1, 2]
    statements = [answer["question"]["statement"] for answer in view["answers"]]
    assert statements[0].endswith("print the sum of two integers.")
    assert statements[1].startswith("Linked list V")
    assert statements[2].startswith("Graph search V")
    assert missing.status_code == 404
    assert run.status_code == 202
    assert handed.json()["state"] == "submitted"
    session = session_of(sqlite_db, paper["id"], students[0])
    assert [(a.language, a.submission is not None) for a in session.answers] == [
        ("python", True),
        ("python", True),
        ("cpp", True),
    ]
    # The practice run ran the version of Q2 the seat got
    practice = sqlite_db.get(Submission, run.json()["id"])
    assert practice.variant_id == session.answers[1].variant_id
    # Each answer's autosaves are its own
    snapshots = sqlite_db.scalars(select(CodeSnapshot)).all()
    assert {s.answer_id for s in snapshots} == {a.id for a in session.answers}


def test_marks_add_up_over_the_questions_and_each_can_be_set_by_hand(
    sign_in, as_teacher, sqlite_db, students, paper
):
    student = sign_in(students[0])
    path = f"/api/student/exams/{paper['id']}"
    student.post(f"{path}/start")
    student.put(f"{path}/code", json={"question": 0, "language": "python", "code": SUM})
    # Q2 is left empty, so it earns nothing
    student.post(f"{path}/submit", json={"question": 2, "language": "python", "code": SUM})
    session = session_of(sqlite_db, paper["id"], students[0])
    first, empty, third = session.answers
    grade(sqlite_db, first.submission_id, FakeSandbox())
    assert viva.marks(session).tests is None  # Q3 is still being graded
    grade(sqlite_db, third.submission_id, FakeSandbox(lambda stdin: FakeSandbox().program("0 0")))

    assert (viva.test_marks(first), viva.test_marks(empty), viva.test_marks(third)) == (10, 0, 0)
    assert viva.marks(session).tests == 10
    assert viva.marks(session).out_of == 40

    review = f"/api/exams/{paper['id']}/sessions/{session.id}/tests"
    too_many = as_teacher.put(review, json={"answer_id": third.id, "marks": 11, "reason": "x x"})
    changed = as_teacher.put(
        review, json={"answer_id": third.id, "marks": 6, "reason": "Off by one only"}
    )
    other = as_teacher.put(review, json={"answer_id": 999, "marks": 1, "reason": "x x"})

    assert too_many.status_code == 422
    assert changed.json()["marks"]["tests"] == 16
    assert changed.json()["changes"][-1]["position"] == 2
    assert other.status_code == 404
    detail = as_teacher.get(f"/api/exams/{paper['id']}/sessions/{session.id}").json()
    assert [(a["marks"], a["set_by_teacher"]) for a in detail["answers"]] == [
        (10, False),
        (0, False),
        (6, True),
    ]
    assert detail["answers"][0]["code"] == SUM


def test_the_viva_is_spread_over_the_answers(sign_in, sqlite_db, students, paper):
    app.dependency_overrides[get_sandbox] = lambda: FakeSandbox()
    student = sign_in(students[0])
    path = f"/api/student/exams/{paper['id']}"
    student.post(f"{path}/start")
    for position in range(3):
        code = SUM.replace("a + b", f"b + a + {position} - {position}")
        student.put(f"{path}/code", json={"question": position, "language": "python", "code": code})
    student.post(f"{path}/submit", json={"question": 0, "language": "python", "code": SUM})
    session = session_of(sqlite_db, paper["id"], students[0])
    llm = FakeLLM(viva_questions())

    viva.write_questions(sqlite_db, session.id, FakeSandbox(), llm)

    about = [question.about.question.position for question in session.viva]
    assert sorted(about) == [0, 1, 2]
    assert [q.kind for q in session.viva] == [VivaKind.explain, VivaKind.modify, VivaKind.predict]
    # Each question is asked about its own program
    prompt = llm.prompts[0]
    assert prompt.count("=== For the") == 3
    assert "Linked list" in prompt and "Graph search" in prompt
    # The predict question ran the code of the answer it is about
    shown = student.get(f"{path}/viva").json()["questions"]
    assert [q["about"] for q in shown] == about


def test_one_answer_handed_in_keeps_the_viva_on_it(sign_in, sqlite_db, students, paper):
    student = sign_in(students[1])
    path = f"/api/student/exams/{paper['id']}"
    student.post(f"{path}/start")
    student.post(f"{path}/submit", json={"question": 1, "language": "python", "code": SUM})
    session = session_of(sqlite_db, paper["id"], students[1])
    llm = FakeLLM(viva_questions())

    viva.write_questions(sqlite_db, session.id, FakeSandbox(), llm)

    assert {question.about.question.position for question in session.viva} == {1}
    assert "=== For the" not in llm.prompts[0]


def test_fallback_questions_cover_the_answers_too(sign_in, sqlite_db, students, paper):
    student = sign_in(students[2])
    path = f"/api/student/exams/{paper['id']}"
    student.post(f"{path}/start")
    student.put(f"{path}/code", json={"question": 0, "language": "python", "code": SUM})
    student.post(f"{path}/submit", json={"question": 2, "language": "python", "code": SUM})
    session = session_of(sqlite_db, paper["id"], students[2])

    viva.fall_back(sqlite_db, session.id, FakeSandbox())

    assert len(session.viva) == 3
    assert {q.about.question.position for q in session.viva} == {0, 2}
    assert session.viva[2].kind == VivaKind.predict


def test_the_copy_check_compares_answers_to_the_same_question(
    monkeypatch, sign_in, sqlite_db, students, paper
):
    for student in students:
        client = sign_in(student)
        path = f"/api/student/exams/{paper['id']}"
        client.post(f"{path}/start")
        client.put(f"{path}/code", json={"question": 0, "language": "python", "code": SUM})
        client.post(f"{path}/submit", json={"question": 1, "language": "python", "code": SUM})
    calls = []

    def fake(language, sources):
        calls.append((language, sorted(sources)))
        return copycheck.Found()

    monkeypatch.setattr(copycheck, "jplag", fake)
    exam = sqlite_db.get(Exam, paper["id"])
    check = copycheck.queue(sqlite_db, exam)
    sqlite_db.commit()

    copycheck.run(sqlite_db, check.id)

    by_question = [
        sorted(str(a.id) for s in exam.sessions for a in s.answers if a.question.position == p)
        for p in (0, 1)
    ]
    assert calls == [("python", by_question[0]), ("python", by_question[1])]
    assert check.answers == 8


def test_an_exam_can_mix_sql_and_programming_questions(
    as_teacher, sign_in, sqlite_db, teacher, problems, students
):
    sql = pool(sqlite_db, teacher, "Department totals", "sql")
    mixed = [sql, problems[0]]

    no_sql = as_teacher.post("/api/exams", json=body(mixed))
    only_sql = as_teacher.post("/api/exams", json=body(mixed, languages=["sql"]))
    exam = as_teacher.post("/api/exams", json=body(mixed, languages=["sql", "python"])).json()

    assert (no_sql.status_code, only_sql.status_code) == (422, 422)
    assert [q["languages"] for q in exam["questions"]] == [["sql"], ["python"]]
    plan = {"students": [{"roll_no": students[0].roll_no}]}
    as_teacher.put(f"/api/exams/{exam['id']}/seats", json=plan)
    as_teacher.post(f"/api/exams/{exam['id']}/start")
    student = sign_in(students[0])
    path = f"/api/student/exams/{exam['id']}"
    student.post(f"{path}/start")
    wrong = student.put(f"{path}/code", json={"question": 0, "language": "python", "code": "x"})
    right = student.put(f"{path}/code", json={"question": 0, "language": "sql", "code": QUERY})
    code = student.put(f"{path}/code", json={"question": 1, "language": "sql", "code": QUERY})

    assert wrong.status_code == 422
    assert wrong.json()["detail"] == "Q1 can be answered only in: sql."
    assert right.status_code == 200
    assert code.status_code == 422


def test_changing_only_the_marks_keeps_the_seated_versions(as_teacher, problems, students):
    exam = as_teacher.post("/api/exams", json=body(problems)).json()
    plan = {"students": [{"roll_no": student.roll_no} for student in students]}
    seated = as_teacher.put(f"/api/exams/{exam['id']}/seats", json=plan).json()
    versions = [[a["variant_id"] for a in s["answers"]] for s in seated["sessions"]]

    marks = body(problems)
    marks["questions"][1]["marks"] = 20
    remarked = as_teacher.put(f"/api/exams/{exam['id']}", json=marks).json()
    reordered = as_teacher.put(f"/api/exams/{exam['id']}", json=body(problems[::-1][:2])).json()

    assert [[a["variant_id"] for a in s["answers"]] for s in remarked["sessions"]] == versions
    assert remarked["test_marks"] == 40
    assert [q["problem_title"] for q in reordered["questions"]] == ["Graph search", "Linked list"]
    assert all(len(s["answers"]) == 2 for s in reordered["sessions"])
    assert reordered["test_marks"] == 20


def test_a_problem_in_any_question_cant_be_deleted(as_teacher, sqlite_db, problems, students):
    as_teacher.post("/api/exams", json=body(problems))

    response = as_teacher.delete(f"/api/problems/{problems[2].id}")

    assert response.status_code == 409
    assert sqlite_db.get(Problem, problems[2].id) is not None
    assert sqlite_db.scalars(select(Answer)).all() == []
