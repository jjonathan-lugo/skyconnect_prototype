"""In-process event handling, standing in for the event stream (ADR-02, ADR-08).

Events and everything their handlers save belong to the caller's transaction, so an
event, its change, and its alerts are saved together or not at all.
"""

import json
from collections.abc import Callable

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.alerts import service as alerts_service

# Which functions react to each event type.
HANDLERS: dict[str, list[Callable[[Session, dict], None]]] = {
    "assignment_changed": [alerts_service.alert_assigned_crew],
}


def publish_event(session: Session, event_type: str, payload: dict) -> None:
    """Save an event, then pass it to its handlers."""
    session.execute(
        text(
            "INSERT INTO event (type, payload, created_at)"
            " VALUES (:type, CAST(:payload AS JSONB), now() AT TIME ZONE 'America/New_York')"
        ),
        {"type": event_type, "payload": json.dumps(payload)},
    )
    for handler in HANDLERS.get(event_type, []):
        handler(session, payload)
