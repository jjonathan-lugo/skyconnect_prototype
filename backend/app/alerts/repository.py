"""Alerts data access. All times are local MIA time."""

from collections.abc import Sequence

from sqlalchemy import Row, text
from sqlalchemy.orm import Session


def insert_alert_for_crew(
    session: Session, crew_id: str, alert_type: str, message: str
) -> None:
    """Create an alert for the crew member's login. Without a login, nothing is created."""
    session.execute(
        text(
            "INSERT INTO alert (recipient_user_id, type, message, created_at)"
            " SELECT user_id, :type, :message, now() AT TIME ZONE 'America/New_York'"
            " FROM app_user WHERE crew_id = :crew_id"
        ),
        {"crew_id": crew_id, "type": alert_type, "message": message},
    )


def get_alerts(session: Session, user_id: int) -> Sequence[Row]:
    return session.execute(
        text("SELECT * FROM alert WHERE recipient_user_id = :user_id ORDER BY alert_id DESC"),
        {"user_id": user_id},
    ).all()


def acknowledge_alert(session: Session, alert_id: int, user_id: int) -> Row | None:
    """Acknowledge the alert only if it belongs to the user."""
    return session.execute(
        text(
            "UPDATE alert SET acknowledged = true"
            " WHERE alert_id = :alert_id AND recipient_user_id = :user_id RETURNING *"
        ),
        {"alert_id": alert_id, "user_id": user_id},
    ).one_or_none()
