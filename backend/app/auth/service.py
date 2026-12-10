"""Auth service logic: login, tokens, and the reusable permission checks (NFRSec-06)."""

import secrets
from datetime import UTC, datetime, timedelta
from typing import Annotated, Literal

import jwt
from fastapi import Depends, HTTPException, Request, status
from pydantic import BaseModel, ConfigDict
from sqlalchemy.orm import Session

from app.auth import repository
from app.auth.passwords import hash_password, verify_password
from app.config import settings

TOKEN_LIFETIME = timedelta(hours=8)  # about one work shift
_ALGORITHM = "HS256"

# Checked when the username does not exist, so both kinds of failed login take
# about the same time and do not reveal which usernames are real.
_UNKNOWN_USER_HASH = hash_password(secrets.token_hex())


class UserInfo(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    username: str
    role: Literal["scheduler", "crew"]
    crew_id: str | None


class CurrentUser(UserInfo):
    user_id: int


def authenticate(session: Session, username: str, password: str) -> CurrentUser | None:
    """Return the user if the username and password are correct, otherwise None."""
    user = repository.get_user_by_username(session, username)
    password_hash = user.password_hash if user else _UNKNOWN_USER_HASH
    if not verify_password(password_hash, password) or user is None:
        return None
    return CurrentUser.model_validate(user)


def create_token(user_id: int, lifetime: timedelta = TOKEN_LIFETIME) -> str:
    """Create a signed token. It holds only the user ID and when it expires."""
    claims = {"sub": str(user_id), "exp": datetime.now(UTC) + lifetime}
    return jwt.encode(claims, settings.secret_key.get_secret_value(), algorithm=_ALGORITHM)


def get_user_from_token(session: Session, token: str) -> CurrentUser | None:
    """Return the token's user, or None if the token is invalid or expired.

    The role is read from the database each time, so it is always current.
    """
    try:
        claims = jwt.decode(
            token,
            settings.secret_key.get_secret_value(),
            algorithms=[_ALGORITHM],
            options={"require": ["sub", "exp"]},
        )
    except jwt.InvalidTokenError:
        return None
    user = repository.get_user_by_id(session, int(claims["sub"]))
    return CurrentUser.model_validate(user) if user else None


def get_current_user(request: Request) -> CurrentUser:
    """Route dependency: the logged-in user, already checked by the middleware."""
    return request.state.user


def require_scheduler(
    user: Annotated[CurrentUser, Depends(get_current_user)],
) -> CurrentUser:
    """Allow schedulers only.

    Use it on a route with Depends(require_scheduler). Service logic can also call
    require_scheduler(user) directly to repeat the check for sensitive actions (ADR-11).
    """
    if user.role != "scheduler":
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Only schedulers can do this")
    return user


def require_own_crew_data(user: CurrentUser, crew_id: str) -> None:
    """Crew members can only reach their own data. Schedulers can view all crew."""
    if user.role != "scheduler" and user.crew_id != crew_id:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "You can only access your own data")
