from sqlalchemy import select

from app.api.students import PASSWORD_ALPHABET, new_password
from app.auth import find_user
from app.models import Role, User
from app.security import verify_password

CLASS_LIST = """Name,Roll No,Email
Simran Kaur,2323512,Simran@College.edu
Arjun Mehta,2323513,arjun@college.edu
"""


def import_csv(api, text: str, **options):
    return api.post("/api/students/import", json={"csv": text, **options})


def test_new_passwords_are_easy_to_copy_from_a_slip():
    password = new_password()

    assert len(password) == 14 and password.count("-") == 2
    assert set(password.replace("-", "")) <= set(PASSWORD_ALPHABET)
    assert not set("0o1lI5s") & set(PASSWORD_ALPHABET)
    assert new_password() != password


def test_importing_a_class_gives_each_student_a_password_once(as_teacher, sqlite_db):
    response = import_csv(as_teacher, CLASS_LIST)

    assert response.status_code == 200, response.text
    result = response.json()
    assert result["problems"] == [] and result["already_there"] == []
    assert [(s["name"], s["roll_no"]) for s in result["added"]] == [
        ("Simran Kaur", "2323512"),
        ("Arjun Mehta", "2323513"),
    ]
    simran = find_user(sqlite_db, "2323512")
    assert (simran.role, simran.email) == (Role.student, "simran@college.edu")
    assert verify_password(result["added"][0]["password"], simran.password_hash)
    # The list never shows passwords again
    listed = as_teacher.get("/api/students").json()
    assert [s["roll_no"] for s in listed] == ["2323512", "2323513"]
    assert all("password" not in s for s in listed)


def test_importing_the_same_file_again_adds_nobody(as_teacher):
    import_csv(as_teacher, CLASS_LIST)

    again = import_csv(as_teacher, CLASS_LIST).json()

    assert again["added"] == []
    assert again["already_there"] == ["2323512", "2323513"]


def test_a_dry_run_says_what_would_happen_without_adding_anyone(as_teacher, sqlite_db):
    result = import_csv(as_teacher, CLASS_LIST, dry_run=True).json()

    assert result["dry_run"] is True
    assert [(s["roll_no"], s["password"]) for s in result["added"]] == [
        ("2323512", None),
        ("2323513", None),
    ]
    assert sqlite_db.scalars(select(User).where(User.role == Role.student)).all() == []


def test_headers_can_be_spelled_differently_and_excel_quirks_are_fine(as_teacher):
    text = "﻿E-mail;Student Name;Roll Number\n  s@c.edu ; Simran Kaur ;2323512\n;;\n"

    result = import_csv(as_teacher, text).json()

    assert [(s["name"], s["roll_no"]) for s in result["added"]] == [("Simran Kaur", "2323512")]


def test_any_bad_row_stops_the_whole_import(as_teacher, sqlite_db, students):
    text = (
        "name,roll no,email\n"
        "Simran Kaur,2323512,simran@college.edu\n"
        ",2323513,arjun@college.edu\n"
        "Bad Mail,2323514,not-an-email\n"
        "Copy,2323512,copy@college.edu\n"
        "Taken,2323501,new@college.edu\n"
        "Spaces,23 235,sp@college.edu\n"
    )

    result = import_csv(as_teacher, text).json()

    assert result["added"] == []
    assert [(p["line"], p["message"]) for p in result["problems"]] == [
        (3, "The name is empty."),
        (4, "'not-an-email' is not an email address."),
        (5, "2323512 is also on line 2."),
        (6, "Student 1 already has the roll number 2323501."),
        (7, "'23 235' is not a roll number (no spaces or @)."),
    ]
    assert find_user(sqlite_db, "2323512") is None


def test_a_file_without_the_right_columns_is_refused(as_teacher):
    result = import_csv(as_teacher, "name,email\nSimran,s@c.edu\n").json()

    assert result["problems"] == [
        {
            "line": 1,
            "message": "The first line needs the column names name, roll no and email; "
            "roll no is missing.",
        }
    ]
    header_only = import_csv(as_teacher, "name,roll no,email\n").json()
    assert header_only["problems"][0]["message"] == "There are no students under the header."


def test_fixing_a_typo_keeps_the_password(as_teacher, sqlite_db, students):
    student = students[0]
    before = student.password_hash

    response = as_teacher.put(
        f"/api/students/{student.id}",
        json={"name": " Simran Kaur ", "roll_no": "2323512", "email": "Simran@College.edu"},
    )

    assert response.status_code == 200, response.text
    assert response.json()["name"] == "Simran Kaur"
    sqlite_db.refresh(student)
    assert (student.roll_no, student.email, student.password_hash) == (
        "2323512",
        "simran@college.edu",
        before,
    )


def test_a_fix_cannot_take_another_students_roll_number(as_teacher, students):
    response = as_teacher.put(
        f"/api/students/{students[0].id}",
        json={"name": "Student 1", "roll_no": "2323502", "email": "s1@college.edu"},
    )

    assert response.status_code == 422
    assert response.json()["detail"] == "Student 2 already has the roll number 2323502."


def test_a_new_password_replaces_the_old_one(as_teacher, sqlite_db, students):
    response = as_teacher.post(f"/api/students/{students[0].id}/password")

    assert response.status_code == 200
    sqlite_db.refresh(students[0])
    assert verify_password(response.json()["password"], students[0].password_hash)


def test_a_new_password_signs_out_the_old_login(as_teacher, sign_in, students):
    signed_in = sign_in(students[0])
    assert signed_in.get("/api/auth/me").status_code == 200

    as_teacher.post(f"/api/students/{students[0].id}/password")

    assert signed_in.get("/api/auth/me").status_code == 401


def test_teachers_are_not_students(as_teacher, teacher):
    assert as_teacher.post(f"/api/students/{teacher.id}/password").status_code == 404
    assert as_teacher.delete(f"/api/students/{teacher.id}").status_code == 404


def test_removing_a_student_who_only_has_a_draft_seat(as_teacher, sqlite_db, draft, students):
    response = as_teacher.delete(f"/api/students/{students[3].id}")

    assert response.status_code == 204
    assert find_user(sqlite_db, "2323504") is None
    seated = as_teacher.get(f"/api/exams/{draft['id']}").json()["sessions"]
    assert len(seated) == 3


def test_a_student_who_sat_an_exam_is_kept(as_teacher, live, students):
    response = as_teacher.delete(f"/api/students/{students[0].id}")

    assert response.status_code == 409
    assert "DS Lab: Practical Exam 1" in response.json()["detail"]
    counts = {s["roll_no"]: s["exams"] for s in as_teacher.get("/api/students").json()}
    assert counts["2323501"] == 1


def test_students_cannot_see_the_class_list(sign_in, students):
    assert sign_in(students[0]).get("/api/students").status_code == 403


def test_csv_parse_error_reports_a_problem_without_importing_partial_rows(as_teacher, sqlite_db):
    text = CLASS_LIST + f"{'x' * 140_000},42,large@college.edu\n"

    response = import_csv(as_teacher, text)

    assert response.status_code == 200
    result = response.json()
    assert result["added"] == []
    assert len(result["problems"]) == 1
    assert "Invalid CSV" in result["problems"][0]["message"]
    assert sqlite_db.scalars(select(User).where(User.role == Role.student)).all() == []
