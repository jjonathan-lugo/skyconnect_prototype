"""Alerts service logic (FR1-02).

Alerts belong to a login, so ownership is checked by user ID. Not even a scheduler can
see or acknowledge someone else's alert.
"""

from datetime import datetime

from fastapi import HTTPException, status
from pydantic import BaseModel, ConfigDict
from sqlalchemy.orm import Session

from app.alerts import repository
from app.auth.service import CurrentUser


class Alert(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    alert_id: int
    type: str
    message: str
    acknowledged: bool
    created_at: datetime


def alert_assigned_crew(session: Session, event: dict) -> None:
    """Event handler: tell a crew member about their new assignment.

    Someone who was replaced gets no alert (brief section 2).
    """
    departure = datetime.fromisoformat(event["departure_time"])
    repository.insert_alert_for_crew(
        session,
        event["crew_id"],
        "assignment",
        f"You have been assigned to {event['flight_number']},"
        f" departing {departure:%Y-%m-%d %H:%M} (Miami time)",
    )


def get_own_alerts(session: Session, user: CurrentUser) -> list[Alert]:
    return [Alert.model_validate(row) for row in repository.get_alerts(session, user.user_id)]


def acknowledge_own_alert(session: Session, user: CurrentUser, alert_id: int) -> Alert:
    with session.begin():
        alert = repository.acknowledge_alert(session, alert_id, user.user_id)
    if alert is None:
        # The same answer for someone else's alert, so it does not reveal that it exists.
        raise HTTPException(status.HTTP_404_NOT_FOUND, f"Alert {alert_id} not found")
    return Alert.model_validate(alert)
