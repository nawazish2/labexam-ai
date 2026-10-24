"""Who is signed in, and which role may use a route. A route asks for one of CurrentUser,
Teacher or Student; anyone else gets 401 (not signed in) or 403 (wrong role)."""

from typing import Annotated

from fastapi import Cookie, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import Role, User
from app.security import read_token

SESSION_COOKIE = "labexam_session"


def find_user(db: Session, login: str) -> User | None:
    """Students sign in with their roll number and teachers with their email (any case)."""
    login = login.strip()
    if "@" in login:
        return db.scalar(select(User).where(User.email == login.lower()))
    return db.scalar(select(User).where(User.roll_no == login))


def current_user(
    db: Annotated[Session, Depends(get_db)],
    token: Annotated[str | None, Cookie(alias=SESSION_COOKIE)] = None,
) -> User:
    user_id = read_token(token) if token else None
    # Looked up on every request, so a deleted account stops working at once
    user = db.get(User, user_id) if user_id is not None else None
    if user is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Please sign in.")
    return user


def require_role(role: Role):
    def check(user: Annotated[User, Depends(current_user)]) -> User:
        if user.role != role:
            raise HTTPException(status.HTTP_403_FORBIDDEN, f"Only {role}s can use this.")
        return user

    return check


CurrentUser = Annotated[User, Depends(current_user)]
Teacher = Annotated[User, Depends(require_role(Role.teacher))]
Student = Annotated[User, Depends(require_role(Role.student))]
