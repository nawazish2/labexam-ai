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


def user_for(db: Session, token: str | None) -> User | None:
    """Who a login cookie belongs to. Looked up on every request, so a deleted account, or a
    login made before the password was reset, stops working at once."""
    claims = read_token(token) if token else None
    if claims is None:
        return None
    user_id, version = claims
    user = db.get(User, user_id)
    return user if user is not None and user.token_version == version else None


def current_user(
    db: Annotated[Session, Depends(get_db)],
    token: Annotated[str | None, Cookie(alias=SESSION_COOKIE)] = None,
) -> User:
    user = user_for(db, token)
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
