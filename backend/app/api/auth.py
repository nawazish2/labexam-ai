from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.orm import Session

from app.auth import SESSION_COOKIE, CurrentUser, find_user
from app.config import get_settings
from app.db import get_db
from app.models import Role
from app.security import DUMMY_HASH, create_token, hash_password, needs_rehash, verify_password

router = APIRouter(prefix="/auth", tags=["auth"])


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
    user = find_user(db, body.login)
    password_ok = verify_password(body.password, user.password_hash if user else DUMMY_HASH)
    if user is None or not password_ok:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Wrong roll number, email or password.")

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
def logout(response: Response) -> None:
    response.delete_cookie(SESSION_COOKIE, path="/api", httponly=True, samesite="lax")


@router.get("/me")
def me(user: CurrentUser) -> Me:
    """The signed-in user, or 401. The web app calls this to decide which pages to show."""
    return Me.model_validate(user)
