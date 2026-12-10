"""Crew scheduling service logic."""

from datetime import datetime

from fastapi import HTTPException, status
from pydantic import BaseModel, ConfigDict
from sqlalchemy.orm import Session

from app.audit import repository as audit_repository
from app.auth.service import CurrentUser, require_scheduler
from app.crew_scheduling import repository
from app.crew_scheduling.rest_check import check_rest


class Assignment(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    assignment_id: int
    crew_id: str
    segment_id: str
    source: str
    is_active: bool
    created_at: datetime


# FR3-01, FR3-02, NFRRel-02
def assign_manually(
    session: Session, user: CurrentUser, crew_id: str, segment_id: str, reason: str
) -> Assignment:
    """Assign a hand-picked crew member to a segment, which counts as an override.

    The assignment, its audit row, and the event are saved in one transaction. If a
    check or any part of the save fails, nothing is saved.
    """
    require_scheduler(user)  # second role check, inside the scheduling logic (ADR-11)

    with session.begin():
        # Both rows stay locked until the transaction ends, so a simultaneous request
        # waits here and is then checked against what this one saved. Always lock the
        # segment first, so two requests cannot end up waiting for each other.
        segment = repository.lock_segment(session, segment_id)
        if segment is None:
            raise HTTPException(status.HTTP_404_NOT_FOUND, f"Segment {segment_id} not found")
        crew_member = repository.lock_crew_member(session, crew_id)
        if crew_member is None:
            raise HTTPException(status.HTTP_404_NOT_FOUND, f"Crew member {crew_id} not found")

        rest = check_rest(session, crew_id, segment)
        if not rest.passed:
            raise HTTPException(status.HTTP_409_CONFLICT, rest.reason)

        if crew_member.role == "pilot":
            pilot_name = repository.get_active_pilot_name(session, segment_id)
            if pilot_name:
                raise HTTPException(
                    status.HTTP_409_CONFLICT,
                    f"{segment.flight_number} already has a pilot ({pilot_name})",
                )

        assignment = Assignment.model_validate(
            repository.insert_assignment(session, crew_id, segment_id, source="override")
        )
        audit_repository.insert_assignment_audit(
            session, assignment.assignment_id, changed_by=user.username, change_reason=reason
        )
        repository.insert_event(
            session,
            "assignment_changed",
            {
                "assignment_id": assignment.assignment_id,
                "crew_id": crew_id,
                "segment_id": segment_id,
            },
        )
    return assignment
