from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import Role, User
from app.security import (
    COOKIE,
    TOKEN_HOURS,
    create_token,
    current_user,
    verify_password,
)

router = APIRouter(prefix="/auth", tags=["auth"])


class Login(BaseModel):
    email: str
    password: str


class UserOut(BaseModel):
    id: int
    name: str
    email: str
    role: Role


@router.post("/login")
def login(body: Login, response: Response, db: Annotated[Session, Depends(get_db)]) -> UserOut:
    user = db.scalar(select(User).where(User.email == body.email.strip().lower()))
    if user is None or not verify_password(body.password, user.password_hash):
        # One message for both cases, so the page does not reveal which emails exist
        raise HTTPException(401, "Wrong email or password")
    response.set_cookie(
        COOKIE,
        create_token(user),
        max_age=TOKEN_HOURS * 3600,
        httponly=True,
        samesite="lax",
    )
    return UserOut.model_validate(user, from_attributes=True)


@router.post("/logout", status_code=204)
def logout(response: Response) -> None:
    response.delete_cookie(COOKIE)


@router.get("/me")
def me(user: Annotated[User, Depends(current_user)]) -> UserOut:
    return UserOut.model_validate(user, from_attributes=True)
