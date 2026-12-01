import logging

from fastapi import FastAPI

from app.api import (
    auth,
    copy_check,
    exams,
    health,
    live,
    problems,
    student,
    students,
    submissions,
    trial,
    variants,
    viva,
)
from app.config import DEV_JWT_SECRET, get_settings

app = FastAPI(title="LabExam AI", version="0.1.0")

if get_settings().jwt_secret == DEV_JWT_SECRET:
    logging.getLogger("uvicorn.error").warning(
        "JWT_SECRET is not set, so logins are signed with a public development key. "
        "Set it in .env before the team trial (see .env.example)."
    )

# Every route lives under /api, so nginx and the Vite dev server can forward one prefix.
app.include_router(health.router, prefix="/api")
app.include_router(auth.router, prefix="/api")
app.include_router(problems.router, prefix="/api")
app.include_router(variants.router, prefix="/api")
app.include_router(submissions.router, prefix="/api")
app.include_router(exams.router, prefix="/api")
app.include_router(copy_check.router, prefix="/api")
app.include_router(students.router, prefix="/api")
app.include_router(student.router, prefix="/api")
app.include_router(viva.student_router, prefix="/api")
app.include_router(viva.teacher_router, prefix="/api")
app.include_router(live.student_router, prefix="/api")
app.include_router(live.teacher_router, prefix="/api")
app.include_router(trial.router, prefix="/api")
