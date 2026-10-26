"""Live updates over WebSockets, so pages don't have to keep asking.

    /api/student/exams/{exam_id}/live   the student's clock: the server's time, their deadline
                                        and where they are in the exam
    /api/exams/{exam_id}/live           the teacher's live view: the whole exam, every seat

Each socket sends a message straight away, then again whenever something changes (the
teacher starts the exam or gives extra time, the server hands in at the deadline, an answer
is graded), and at least every HEARTBEAT seconds otherwise. Every message carries the
server's `now`, so the page counts down from the server's clock rather than the laptop's.
Messages look like {"type": "clock" | "exam", "data": {...}}.

The database stays the only source of truth: a socket looks every TICK seconds with a short
session of its own, so the worker, the API and any number of tabs never need to talk to each
other, and a page that loses its socket loses nothing (the HTTP routes return the same data;
reconnecting is enough to resume). Closing codes: 4401 not signed in, 4403 not allowed,
4404 no such exam or not seated in it.
"""

import asyncio
from collections.abc import Callable
from contextlib import AbstractContextManager, suppress
from datetime import datetime
from typing import Annotated, Any

from fastapi import APIRouter, Depends, WebSocket, WebSocketDisconnect
from fastapi.concurrency import run_in_threadpool
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from app import exams
from app.api import exams as teacher_api
from app.api import student as student_api
from app.auth import SESSION_COOKIE
from app.db import get_session_factory
from app.models import Exam, ExamSession, Role, SessionState, User, utcnow
from app.security import read_token

# How often a socket looks at the database, and the longest it stays quiet
TICK = 2.0
HEARTBEAT = 15.0

student_router = APIRouter(prefix="/student/exams", tags=["live"])
teacher_router = APIRouter(prefix="/exams", tags=["live"])

Sessions = Annotated[Callable[[], AbstractContextManager[Session]], Depends(get_session_factory)]


class ClockOut(BaseModel):
    exam_status: student_api.ExamStatus
    state: SessionState
    # When the teacher started the exam: the page fetches the question once this is set
    started_at: datetime | None
    deadline: datetime | None
    now: datetime
    submitted_at: datetime | None
    auto_submitted: bool
    result: student_api.ResultOut | None


class Closed(Exception):
    def __init__(self, code: int, reason: str) -> None:
        self.code, self.reason = code, reason


def signed_in(db: Session, websocket: WebSocket, role: Role) -> User:
    # The login cookie is SameSite=Lax, but a socket isn't covered by CORS, so make sure the
    # page asking is our own before trusting the cookie it sent
    origin, host = websocket.headers.get("origin"), websocket.headers.get("host")
    if origin and origin.split("://", 1)[-1] != host:
        raise Closed(4403, "Open the exam from LabExam AI itself.")
    token = websocket.cookies.get(SESSION_COOKIE)
    user_id = read_token(token) if token else None
    user = db.get(User, user_id) if user_id is not None else None
    if user is None:
        raise Closed(4401, "Please sign in.")
    if user.role != role:
        raise Closed(4403, f"Only {role}s can use this.")
    return user


def student_clock(db: Session, websocket: WebSocket, exam_id: int) -> dict:
    student = signed_in(db, websocket, Role.student)
    session = db.scalar(
        select(ExamSession).where(
            ExamSession.exam_id == exam_id, ExamSession.student_id == student.id
        )
    )
    if session is None:
        raise Closed(4404, "You aren't seated in this exam.")
    now = utcnow()
    student_api.catch_up(db, session, now)
    answer = session.submission
    return ClockOut(
        exam_status=exams.status(session.exam, now),
        state=session.state,
        started_at=session.exam.started_at,
        deadline=session.deadline,
        now=now,
        submitted_at=session.submitted_at,
        auto_submitted=session.auto_submitted,
        result=student_api.ResultOut(status=answer.status, passed=answer.passed, total=answer.total)
        if answer
        else None,
    ).model_dump(mode="json")


def teacher_view(db: Session, websocket: WebSocket, exam_id: int) -> dict:
    signed_in(db, websocket, Role.teacher)
    exam = db.get(Exam, exam_id)
    if exam is None:
        raise Closed(4404, "There is no such exam.")
    return teacher_api.exam_out(db, exam).model_dump(mode="json")


def looked_up(
    sessions: Callable[[], AbstractContextManager[Session]],
    look: Callable[[Session, WebSocket, int], dict],
    websocket: WebSocket,
    exam_id: int,
) -> dict:
    with sessions() as db:
        try:
            return look(db, websocket, exam_id)
        finally:
            # Ends the transaction, so the next look sees what others committed since
            db.rollback()
            db.expire_all()


async def follow(
    websocket: WebSocket,
    sessions: Callable[[], AbstractContextManager[Session]],
    kind: str,
    look: Callable[[Session, WebSocket, int], dict],
    exam_id: int,
) -> None:
    await websocket.accept()
    last: dict[str, Any] | None = None
    quiet_since = 0.0
    loop = asyncio.get_running_loop()
    try:
        while True:
            data = await run_in_threadpool(looked_up, sessions, look, websocket, exam_id)
            changed = {k: v for k, v in data.items() if k != "now"}
            if changed != last or loop.time() - quiet_since >= HEARTBEAT:
                await websocket.send_json({"type": kind, "data": data})
                last, quiet_since = changed, loop.time()
            # Waiting for a message doubles as the pause, and notices a closed page at once.
            # Anything the page sends just means "look now".
            with suppress(TimeoutError):
                await asyncio.wait_for(websocket.receive_text(), timeout=TICK)
    except Closed as closed:
        await websocket.close(closed.code, closed.reason)
    except WebSocketDisconnect:
        pass


@student_router.websocket("/{exam_id}/live")
async def student_live(websocket: WebSocket, exam_id: int, sessions: Sessions) -> None:
    await follow(websocket, sessions, "clock", student_clock, exam_id)


@teacher_router.websocket("/{exam_id}/live")
async def teacher_live(websocket: WebSocket, exam_id: int, sessions: Sessions) -> None:
    await follow(websocket, sessions, "exam", teacher_view, exam_id)
