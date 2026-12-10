"""Auth API routes (NFRSec-06)."""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Response, status
from pydantic import BaseModel, Field, SecretStr
from sqlalchemy.orm import Session

from app.auth import service
from app.auth.middleware import COOKIE_NAME
from app.auth.service import CurrentUser, UserInfo, get_current_user
from app.database import get_session

router = APIRouter(prefix="/auth", tags=["auth"])


class LoginRequest(BaseModel):
    username: str = Field(min_length=1, max_length=100)
    password: SecretStr = Field(min_length=1, max_length=200)


@router.post("/login", response_model=UserInfo)
def login(
    credentials: LoginRequest,
    response: Response,
    session: Annotated[Session, Depends(get_session)],
) -> CurrentUser:
    user = service.authenticate(
        session, credentials.username, credentials.password.get_secret_value()
    )
    if user is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Incorrect username or password")
    response.set_cookie(
        COOKIE_NAME,
        service.create_token(user.user_id),
        max_age=int(service.TOKEN_LIFETIME.total_seconds()),
        httponly=True,  # page scripts cannot read it
        samesite="strict",  # other sites cannot use it
        # Not marked secure, because the prototype runs on http://localhost.
    )
    return user


@router.get("/me", response_model=UserInfo)
def me(user: Annotated[CurrentUser, Depends(get_current_user)]) -> CurrentUser:
    return user


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(response: Response) -> None:
    """Clear the login cookie. Page scripts cannot do this, because it is HttpOnly."""
    response.delete_cookie(COOKIE_NAME, httponly=True, samesite="strict")
