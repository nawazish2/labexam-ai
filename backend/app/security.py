"""Password hashes, the signed login cookie, and the dependencies that guard routes."""

from datetime import UTC, datetime, timedelta
from typing import Annotated

import jwt
from fastapi import Depends, HTTPException, Request
from pwdlib import PasswordHash
from sqlalchemy.orm import Session

from app.config import get_settings
from app.db import get_db
from app.models import Role, User

COOKIE = "session"
TOKEN_HOURS = 8

_hasher = PasswordHash.recommended()


def hash_password(plain: str) -> str:
    return _hasher.hash(plain)


def verify_password(plain: str, hashed: str) -> bool:
    return _hasher.verify(plain, hashed)


def create_token(user: User) -> str:
    claims = {
        "sub": str(user.id),
        "role": user.role.value,
        "exp": datetime.now(UTC) + timedelta(hours=TOKEN_HOURS),
    }
    return jwt.encode(claims, get_settings().secret_key, algorithm="HS256")


def read_token(token: str | None) -> int | None:
    """The user id in a valid token, or None if it is missing, bad or expired."""
    if not token:
        return None
    try:
        claims = jwt.decode(token, get_settings().secret_key, algorithms=["HS256"])
    except jwt.InvalidTokenError:
        return None
    return int(claims["sub"])


def current_user(request: Request, db: Annotated[Session, Depends(get_db)]) -> User:
    user_id = read_token(request.cookies.get(COOKIE))
    user = db.get(User, user_id) if user_id else None
    if user is None:
        raise HTTPException(401, "Not signed in")
    return user


def require_role(role: Role):
    def check(user: Annotated[User, Depends(current_user)]) -> User:
        if user.role != role:
            raise HTTPException(403, "Not allowed")
        return user

    return check
