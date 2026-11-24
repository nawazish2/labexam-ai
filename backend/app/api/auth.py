import time
from collections import deque
from threading import Lock
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.orm import Session

from app.auth import SESSION_COOKIE, CurrentUser, find_user, user_for
from app.config import get_settings
from app.db import get_db
from app.models import Role
from app.security import DUMMY_HASH, create_token, hash_password, needs_rehash, verify_password

router = APIRouter(prefix="/auth", tags=["auth"])

# Guessing passwords: after this many wrong ones in a minute for one login from one laptop,
# that laptop waits out the minute. Counted per laptop, so nobody can lock a classmate out.
# Kept in memory: a restart forgetting it costs a guesser nothing worth having.
MAX_WRONG = 5
WRONG_WINDOW = 60.0
_wrong: dict[tuple[str, str], deque[float]] = {}
_wrong_lock = Lock()


def laptop(request: Request) -> str:
    """The address the request came from; behind nginx, the last one nginx added."""
    forwarded = request.headers.get("x-forwarded-for", "").split(",")[-1].strip()
    return forwarded or (request.client.host if request.client else "")


def too_many_wrong(key: tuple[str, str], now: float) -> bool:
    with _wrong_lock:
        times = _wrong.get(key)
        if not times:
            return False
        while times and now - times[0] > WRONG_WINDOW:
            times.popleft()
        if not times:
            del _wrong[key]
        return len(times) >= MAX_WRONG


def note_wrong(key: tuple[str, str], now: float) -> None:
    with _wrong_lock:
        if len(_wrong) > 10_000:  # a flood of made-up logins can't fill the memory
            _wrong.clear()
        _wrong.setdefault(key, deque()).append(now)


class LoginRequest(BaseModel):
    login: str = Field(min_length=1, max_length=255, description="Roll number or email")
    password: str = Field(min_length=1, max_length=256)


class Me(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    role: Role
    email: str
    roll_no: str | None


@router.post("/login")
def login(
    body: LoginRequest,
    request: Request,
    response: Response,
    db: Annotated[Session, Depends(get_db)],
) -> Me:
    """Sign in with a roll number (students) or an email (teachers). Sets the login cookie."""
    key = (body.login.strip().lower(), laptop(request))
    now = time.monotonic()
    if too_many_wrong(key, now):
        raise HTTPException(
            status.HTTP_429_TOO_MANY_REQUESTS,
            "Too many wrong passwords. Wait a minute and try again.",
        )
    user = find_user(db, body.login)
    password_ok = verify_password(body.password, user.password_hash if user else DUMMY_HASH)
    if user is None or not password_ok:
        note_wrong(key, now)
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Wrong roll number, email or password.")
    with _wrong_lock:
        _wrong.pop(key, None)

    if needs_rehash(user.password_hash):
        user.password_hash = hash_password(body.password)
        db.commit()

    # httponly keeps the token away from page scripts; samesite=lax stops other sites from
    # sending it with their requests. Over https (the lab's Wi-Fi, through nginx) the cookie is
    # secure too, so it never travels in the clear; plain http is only the developer's laptop.
    scheme = request.headers.get("x-forwarded-proto", request.url.scheme)
    response.set_cookie(
        SESSION_COOKIE,
        create_token(user.id, user.token_version),
        secure=scheme == "https",
        max_age=get_settings().session_hours * 3600,
        path="/api",
        httponly=True,
        samesite="lax",
    )
    return Me.model_validate(user)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(
    request: Request,
    response: Response,
    db: Annotated[Session, Depends(get_db)],
) -> None:
    user = user_for(db, request.cookies.get(SESSION_COOKIE))
    if user is not None:
        user.token_version += 1
        db.commit()
    scheme = request.headers.get("x-forwarded-proto", request.url.scheme)
    response.delete_cookie(
        SESSION_COOKIE,
        path="/api",
        secure=scheme == "https",
        httponly=True,
        samesite="lax",
    )


@router.get("/me")
def me(user: CurrentUser) -> Me:
    """The signed-in user, or 401. The web app calls this to decide which pages to show."""
    return Me.model_validate(user)
