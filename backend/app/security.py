"""Password hashing (argon2) and the signed token kept in the login cookie."""

from datetime import UTC, datetime, timedelta

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError

from app.config import get_settings

ALGORITHM = "HS256"

_hasher = PasswordHasher()
# Checked when a login names nobody, so an unknown roll number takes as long as a wrong password
# and the response time doesn't reveal who has an account
DUMMY_HASH = _hasher.hash("not-anyone's-password")


def hash_password(password: str) -> str:
    return _hasher.hash(password)


def verify_password(password: str, password_hash: str) -> bool:
    try:
        return _hasher.verify(password_hash, password)
    except (VerificationError, InvalidHashError):
        return False


def needs_rehash(password_hash: str) -> bool:
    """True when the hash was made with older argon2 settings and should be redone."""
    return _hasher.check_needs_rehash(password_hash)


def create_token(user_id: int) -> str:
    settings = get_settings()
    now = datetime.now(UTC)
    expires = now + timedelta(hours=settings.session_hours)
    payload = {"sub": str(user_id), "iat": now, "exp": expires}
    return jwt.encode(payload, settings.jwt_secret, algorithm=ALGORITHM)


def read_token(token: str) -> int | None:
    """The user id in a valid, unexpired token, or None for anything else."""
    try:
        payload = jwt.decode(token, get_settings().jwt_secret, algorithms=[ALGORITHM])
        return int(payload["sub"])
    except (jwt.InvalidTokenError, KeyError, ValueError):
        return None
