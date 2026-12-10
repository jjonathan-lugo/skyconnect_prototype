"""Audit data access (NFRSec-06). All times are local MIA time."""

from sqlalchemy import text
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
