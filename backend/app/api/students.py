"""Students for the teacher: the class list, adding a whole class from a CSV file, fixing a
typo, a new password for a student who forgot theirs, and removing an account.

New passwords are made by the server and shown to the teacher only once, in the response that
made them, so they can be printed on slips and handed out in the lab. Only their hashes are
stored, so a lost slip means a new password, never looking the old one up."""

import csv
import io
import secrets
from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, HTTPException, Response, status
from pydantic import BaseModel, EmailStr, Field, StringConstraints
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.api.problems import Db
from app.auth import Teacher
from app.models import Exam, ExamSession, Role, User
from app.security import hash_password

router = APIRouter(prefix="/students", tags=["students"])

# Big enough for any lab batch, small enough that hashing every password takes seconds
MAX_ROWS = 300
# No 0/O, 1/l/I or 5/S, so a password copied from a printed slip is typed right the first time
PASSWORD_ALPHABET = "abcdefghijkmnpqrtuvwxyz2346789"

Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]
RollNo = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=20, pattern=r"^[^@\s]+$")
]

# What the header of each column may say; the first match wins, and case and spaces don't count
COLUMNS = {
    "name": ("name", "student name", "full name", "student"),
    "roll_no": ("roll no", "roll number", "roll", "rollno", "roll_no", "university roll no"),
    "email": ("email", "e-mail", "email address", "mail"),
}


class StudentOut(BaseModel):
    id: int
    name: str
    roll_no: str
    email: str
    created_at: datetime
    # Exams they have been seated in, started or not
    exams: int


class StudentIn(BaseModel):
    name: Name
    roll_no: RollNo
    email: EmailStr


class ImportIn(BaseModel):
    csv: str = Field(min_length=1, max_length=200_000, description="The file's text")
    dry_run: bool = Field(False, description="Check the file and say what would happen")


class RowProblem(BaseModel):
    line: int
    message: str


class NewLogin(BaseModel):
    """A password shown once. The teacher hands it to the student; nobody can see it again."""

    id: int | None
    name: str
    roll_no: str
    password: str | None


class ImportOut(BaseModel):
    dry_run: bool
    # Nothing is added while any row has a problem, so the teacher fixes the file and tries again
    problems: list[RowProblem]
    added: list[NewLogin]
    # Rows for students who already have an account with the same roll number and email
    already_there: list[str]


def new_password() -> str:
    """Like "k7mq-x4tr-9bze": about 59 bits, plenty for an exam account behind argon2."""
    return "-".join("".join(secrets.choice(PASSWORD_ALPHABET) for _ in range(4)) for _ in range(3))


def exam_counts(db: Session, ids: list[int]) -> dict[int, int]:
    rows = db.execute(
        select(ExamSession.student_id, func.count())
        .where(ExamSession.student_id.in_(ids))
        .group_by(ExamSession.student_id)
    ).all()
    return dict(rows)


def student_out(student: User, exams: int) -> StudentOut:
    return StudentOut(
        id=student.id,
        name=student.name,
        roll_no=student.roll_no or "",
        email=student.email,
        created_at=student.created_at,
        exams=exams,
    )


def get_student(db: Session, student_id: int) -> User:
    student = db.get(User, student_id)
    if student is None or student.role != Role.student:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "There is no such student.")
    return student


def refuse(message: str) -> HTTPException:
    return HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, message)


def clash(db: Session, roll_no: str, email: str, but: int | None = None) -> str | None:
    """Why another account stops these details being used, if one does."""
    query = select(User).where(or_(User.roll_no == roll_no, User.email == email))
    if but is not None:
        query = query.where(User.id != but)
    taken = db.scalars(query).first()
    if taken is None:
        return None
    what = "roll number" if taken.roll_no == roll_no else "email"
    return f"{taken.name} already has the {what} {roll_no if what == 'roll number' else email}."


def header_map(header: list[str]) -> dict[str, int]:
    names = [cell.strip().lower().replace("_", " ") for cell in header]
    found = {}
    for field, aliases in COLUMNS.items():
        for alias in aliases:
            spelled = alias.replace("_", " ")
            if spelled in names:
                found[field] = names.index(spelled)
                break
    return found


def read_rows(text: str) -> tuple[list[tuple[int, dict[str, str]]], list[RowProblem]]:
    """The rows of the file by line number, with the cells under name, roll_no and email."""
    # Excel saves CSV with a byte order mark, and some lab lists use semicolons
    text = text.removeprefix("﻿")
    try:
        dialect = csv.Sniffer().sniff(text.split("\n", 1)[0], delimiters=",;\t")
    except csv.Error:
        dialect = csv.excel
    reader = csv.reader(io.StringIO(text), dialect)
    try:
        lines = list(reader)
    except csv.Error as error:
        return [], [RowProblem(line=max(reader.line_num, 1), message=f"Invalid CSV: {error}.")]
    if not lines:
        return [], [RowProblem(line=1, message="The file is empty.")]
    columns = header_map(lines[0])
    missing = [field.replace("_", " ") for field in COLUMNS if field not in columns]
    if missing:
        return [], [
            RowProblem(
                line=1,
                message=f"The first line needs the column names name, roll no and email; "
                f"{' and '.join(missing)} is missing.",
            )
        ]
    rows = []
    for number, cells in enumerate(lines[1:], start=2):
        if not any(cell.strip() for cell in cells):
            continue
        rows.append(
            (
                number,
                {
                    field: cells[index].strip() if index < len(cells) else ""
                    for field, index in columns.items()
                },
            )
        )
    if not rows:
        return [], [RowProblem(line=2, message="There are no students under the header.")]
    if len(rows) > MAX_ROWS:
        return [], [RowProblem(line=1, message=f"Add at most {MAX_ROWS} students at a time.")]
    return rows, []


def check_row(cells: dict[str, str]) -> StudentIn | str:
    try:
        return StudentIn(**cells)
    except ValueError as error:
        field = error.errors()[0]["loc"][0]  # type: ignore[attr-defined]
        value = cells.get(str(field)) or ""
        if not value:
            return f"The {str(field).replace('_', ' ')} is empty."
        if field == "email":
            return f"{value!r} is not an email address."
        if field == "roll_no":
            return f"{value!r} is not a roll number (no spaces or @)."
        return f"The {field} is too long."


@router.get("")
def list_students(teacher: Teacher, db: Db) -> list[StudentOut]:
    students = db.scalars(
        select(User).where(User.role == Role.student).order_by(User.roll_no)
    ).all()
    counts = exam_counts(db, [student.id for student in students])
    return [student_out(student, counts.get(student.id, 0)) for student in students]


@router.post("/import")
def import_students(body: ImportIn, teacher: Teacher, db: Db) -> ImportOut:
    """Adds every student in a CSV file with name, roll no and email columns, each with a new
    password. Students already added with the same roll number and email are left alone, so
    the same file can be imported twice."""
    rows, problems = read_rows(body.csv)
    checked: list[tuple[int, StudentIn]] = []
    seen: dict[str, int] = {}
    for line, cells in rows:
        row = check_row(cells)
        if isinstance(row, str):
            problems.append(RowProblem(line=line, message=row))
            continue
        row.email = row.email.lower()
        for key in (row.roll_no, row.email):
            if key in seen:
                problems.append(
                    RowProblem(line=line, message=f"{key} is also on line {seen[key]}.")
                )
            seen.setdefault(key, line)
        checked.append((line, row))

    already_there, fresh = [], []
    existing = {
        user.roll_no: user
        for user in db.scalars(
            select(User).where(User.roll_no.in_([row.roll_no for _, row in checked]))
        )
    }
    for line, row in checked:
        user = existing.get(row.roll_no)
        if user and user.role == Role.student and user.email == row.email:
            already_there.append(row.roll_no)
            continue
        reason = clash(db, row.roll_no, row.email)
        if reason:
            problems.append(RowProblem(line=line, message=reason))
        else:
            fresh.append(row)

    problems.sort(key=lambda problem: problem.line)
    if problems or body.dry_run:
        added = (
            []
            if problems
            else [
                NewLogin(id=None, name=row.name, roll_no=row.roll_no, password=None)
                for row in fresh
            ]
        )
        return ImportOut(
            dry_run=body.dry_run, problems=problems, added=added, already_there=already_there
        )

    logins = []
    for row in fresh:
        password = new_password()
        user = User(
            name=row.name,
            email=row.email,
            roll_no=row.roll_no,
            role=Role.student,
            password_hash=hash_password(password),
        )
        db.add(user)
        logins.append((user, password))
    db.commit()
    return ImportOut(
        dry_run=False,
        problems=[],
        added=[
            NewLogin(id=user.id, name=user.name, roll_no=user.roll_no or "", password=password)
            for user, password in logins
        ],
        already_there=already_there,
    )


@router.put("/{student_id}")
def update_student(student_id: int, body: StudentIn, teacher: Teacher, db: Db) -> StudentOut:
    """Fixes a name, roll number or email. The password stays the same."""
    student = get_student(db, student_id)
    email = body.email.lower()
    reason = clash(db, body.roll_no, email, but=student.id)
    if reason:
        raise refuse(reason)
    student.name, student.roll_no, student.email = body.name, body.roll_no, email
    db.commit()
    return student_out(student, exam_counts(db, [student.id]).get(student.id, 0))


@router.post("/{student_id}/password")
def reset_password(student_id: int, teacher: Teacher, db: Db) -> NewLogin:
    """A new password for a student who lost theirs. The old one stops working at once."""
    student = get_student(db, student_id)
    password = new_password()
    student.password_hash = hash_password(password)
    student.token_version += 1  # signs out anyone still using the old password
    db.commit()
    return NewLogin(
        id=student.id, name=student.name, roll_no=student.roll_no or "", password=password
    )


@router.delete("/{student_id}", status_code=status.HTTP_204_NO_CONTENT)
def remove_student(student_id: int, teacher: Teacher, db: Db) -> Response:
    """Removes an account added by mistake. A student who has sat an exam is kept, because
    their code, viva and marks belong to that exam's record."""
    student = get_student(db, student_id)
    sat = db.scalars(
        select(Exam.title)
        .join(ExamSession, ExamSession.exam_id == Exam.id)
        .where(ExamSession.student_id == student.id, Exam.started_at.is_not(None))
    ).first()
    if sat is not None:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            f"{student.name} sat {sat}, so the account is kept with that exam's record.",
        )
    db.delete(student)
    db.commit()
    # The database removed their draft seats too; forget any exam already loaded with them
    db.expire_all()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
