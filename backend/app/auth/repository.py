"""Auth data access."""

from sqlalchemy import Row, text
from sqlalchemy.orm import Session


def get_user_by_username(session: Session, username: str) -> Row | None:
    return session.execute(
        text(
            "SELECT user_id, username, password_hash, role, crew_id"
            " FROM app_user WHERE username = :username"
        ),
        {"username": username},
    ).one_or_none()


def get_user_by_id(session: Session, user_id: int) -> Row | None:
    return session.execute(
        text("SELECT user_id, username, role, crew_id FROM app_user WHERE user_id = :user_id"),
        {"user_id": user_id},
    ).one_or_none()
