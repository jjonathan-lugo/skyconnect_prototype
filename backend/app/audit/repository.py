"""Audit data access (NFRSec-06). All times are local MIA time."""

from collections.abc import Sequence

from sqlalchemy import Row, text
from sqlalchemy.orm import Session


def insert_assignment_audit(
    session: Session, assignment_id: int, changed_by: str, change_reason: str | None
) -> None:
    """Record who changed an assignment and why, in the caller's transaction.

    Only suggested assignments have no reason.
    """
    session.execute(
        text(
            "INSERT INTO assignment_audit (assignment_id, changed_by, change_reason, changed_at)"
            " VALUES (:assignment_id, :changed_by, :change_reason,"
            " now() AT TIME ZONE 'America/New_York')"
        ),
        {
            "assignment_id": assignment_id,
            "changed_by": changed_by,
            "change_reason": change_reason,
        },
    )


def get_audit_log(session: Session) -> Sequence[Row]:
    """Return every audit row with its crew member and flight, newest first."""
    return session.execute(
        text(
            "SELECT u.audit_id, u.changed_at, u.changed_by, u.change_reason,"
            " a.assignment_id, a.crew_id, c.name AS crew_name,"
            " a.segment_id, s.flight_number, a.source, a.is_active"
            " FROM assignment_audit u"
            " JOIN crew_assignment a USING (assignment_id)"
            " JOIN crew_member c USING (crew_id)"
            " JOIN flight_segment s USING (segment_id)"
            " ORDER BY u.audit_id DESC"
        )
    ).all()
