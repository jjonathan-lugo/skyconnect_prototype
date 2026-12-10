"""Health data access."""

from sqlalchemy import text
from sqlalchemy.orm import Session


def ping(session: Session) -> None:
    """Run a trivial query. Raises SQLAlchemyError if the database is unreachable."""
    session.execute(text("SELECT 1"))
