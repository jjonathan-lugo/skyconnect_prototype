"""Crew scheduling service logic.

Every path that saves an assignment goes through _check_and_save, so none of them
can skip the rest check (NFRRel-02, NFRReus-09).
"""

from datetime import datetime
from typing import Literal

from fastapi import HTTPException, status
from pydantic import BaseModel, ConfigDict
from sqlalchemy import Row
from sqlalchemy.orm import Session

from app.audit import repository as audit_repository
from app.auth.service import CurrentUser, require_own_crew_data, require_scheduler
from app.crew_scheduling import repository
from app.crew_scheduling.rest_check import RestCheckResult, check_rest
from app.events import publish_event


class Assignment(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    assignment_id: int
    crew_id: str
    segment_id: str
    source: str
    is_active: bool
    created_at: datetime


class CrewMember(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    crew_id: str
    name: str
    role: str
    base_location: str


class Segment(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    segment_id: str
    flight_number: str
    departure_airport: str
    arrival_airport: str
    departure_time: datetime
    arrival_time: datetime


class ScheduledAssignment(Segment):
    """An active assignment with its crew member and flight details."""

    assignment_id: int
    source: str
    crew_id: str
    crew_name: str
    crew_role: str


class Suggestion(BaseModel):
    crew_id: str
    name: str
    role: str
    reason: str


# FR3-03
def get_crew_schedule(
    session: Session, user: CurrentUser, crew_id: str
) -> list[ScheduledAssignment]:
    """Active assignments of one crew member. Crew members can only see their own."""
    require_own_crew_data(user, crew_id)
    if repository.get_crew_member(session, crew_id) is None:
        raise _not_found("Crew member", crew_id)
    rows = repository.get_active_assignments(session, crew_id)
    return [ScheduledAssignment.model_validate(row) for row in rows]


def get_all_assignments(session: Session) -> list[ScheduledAssignment]:
    rows = repository.get_active_assignments(session)
    return [ScheduledAssignment.model_validate(row) for row in rows]


def get_all_crew(session: Session) -> list[CrewMember]:
    return [CrewMember.model_validate(row) for row in repository.get_all_crew(session)]


def get_all_segments(session: Session) -> list[Segment]:
    return [Segment.model_validate(row) for row in repository.get_all_segments(session)]


# FR3-01
def suggest_crew(session: Session, segment_id: str) -> list[Suggestion]:
    """List the crew who could be assigned to the segment right now."""
    segment = repository.get_segment(session, segment_id)
    if segment is None:
        raise _not_found("Segment", segment_id)

    suggestions = []
    for crew_member in repository.get_all_crew(session):
        result = _check(session, crew_member, segment)
        if result.passed:
            suggestions.append(
                Suggestion(
                    crew_id=crew_member.crew_id,
                    name=crew_member.name,
                    role=crew_member.role,
                    reason=result.reason,
                )
            )
    return suggestions


# FR3-01
def assign_suggested(
    session: Session, user: CurrentUser, crew_id: str, segment_id: str
) -> Assignment:
    """Assign a crew member from the suggestion list. No reason is needed."""
    return _assign(session, user, crew_id, segment_id, source="suggested", reason=None)


# FR3-02
def assign_manually(
    session: Session, user: CurrentUser, crew_id: str, segment_id: str, reason: str
) -> Assignment:
    """Assign a hand-picked crew member, which counts as an override."""
    require_scheduler(user)  # second role check, inside the scheduling logic (ADR-11)
    return _assign(session, user, crew_id, segment_id, source="override", reason=reason)


# FR3-02
def replace_assignment(
    session: Session, user: CurrentUser, assignment_id: int, crew_id: str, reason: str
) -> Assignment:
    """Swap the crew member on an assignment for another, which is an override.

    If the new crew member fails a check, the old assignment stays active.
    """
    require_scheduler(user)  # second role check, inside the scheduling logic (ADR-11)

    with session.begin():
        old = repository.get_assignment(session, assignment_id)
        if old is None:
            raise _not_found("Assignment", assignment_id)

        segment = repository.lock_segment(session, old.segment_id)
        # Always lock crew in the same order, so two requests cannot block each other.
        crew = {
            locked_id: repository.lock_crew_member(session, locked_id)
            for locked_id in sorted({old.crew_id, crew_id})
        }
        old_crew_member, crew_member = crew[old.crew_id], crew[crew_id]
        if crew_member is None:
            raise _not_found("Crew member", crew_id)
        if crew_id == old.crew_id:
            raise _conflict(f"{crew_member.name} is already the person on this assignment")
        if crew_member.role != old_crew_member.role:
            raise _conflict(
                f"{crew_member.name} does not have the same role as {old_crew_member.name}"
            )

        # Deactivate first, so the old pilot does not block the new one. If the check
        # below fails, the transaction is undone and the old row is active again.
        if not repository.deactivate_assignment(session, assignment_id):
            raise _conflict("This assignment is no longer active")
        return _check_and_save(
            session, user, crew_member, segment, source="override", reason=reason, replaces=old
        )


def _assign(
    session: Session,
    user: CurrentUser,
    crew_id: str,
    segment_id: str,
    source: Literal["suggested", "override"],
    reason: str | None,
) -> Assignment:
    with session.begin():
        # Both rows stay locked until the transaction ends, so a simultaneous request
        # waits here and is then checked against what this one saved. Always lock the
        # segment first, so two requests cannot end up waiting for each other.
        segment = repository.lock_segment(session, segment_id)
        if segment is None:
            raise _not_found("Segment", segment_id)
        crew_member = repository.lock_crew_member(session, crew_id)
        if crew_member is None:
            raise _not_found("Crew member", crew_id)
        return _check_and_save(session, user, crew_member, segment, source, reason)


def _check(session: Session, crew_member: Row, segment: Row) -> RestCheckResult:
    """The full check: the shared rest check, then at most one pilot per segment."""
    result = check_rest(session, crew_member.crew_id, segment)
    if result.passed and crew_member.role == "pilot":
        pilot_name = repository.get_active_pilot_name(session, segment.segment_id)
        if pilot_name:
            return RestCheckResult(
                False, f"{segment.flight_number} already has a pilot ({pilot_name})"
            )
    return result


def _check_and_save(
    session: Session,
    user: CurrentUser,
    crew_member: Row,
    segment: Row,
    source: Literal["suggested", "override"],
    reason: str | None,
    replaces: Row | None = None,
) -> Assignment:
    """Run the full check, then save the assignment, audit, event, and alert.

    Runs inside the caller's transaction, with the segment and crew already locked.
    Any error undoes the whole transaction.
    """
    result = _check(session, crew_member, segment)
    if not result.passed:
        raise _conflict(result.reason)

    assignment = Assignment.model_validate(
        repository.insert_assignment(session, crew_member.crew_id, segment.segment_id, source)
    )
    event = {
        "assignment_id": assignment.assignment_id,
        "crew_id": assignment.crew_id,
        "segment_id": assignment.segment_id,
        "flight_number": segment.flight_number,
        "departure_time": segment.departure_time.isoformat(),
    }
    audited_ids = [assignment.assignment_id]
    if replaces is not None:
        event["replaced_assignment_id"] = replaces.assignment_id
        event["replaced_crew_id"] = replaces.crew_id
        # The old assignment gets its own audit row, so its history shows who ended it.
        audited_ids.insert(0, replaces.assignment_id)

    for audited_id in audited_ids:
        audit_repository.insert_assignment_audit(
            session, audited_id, changed_by=user.username, change_reason=reason
        )
    publish_event(session, "assignment_changed", event)  # also creates the alert
    return assignment


def _not_found(what: str, its_id: str | int) -> HTTPException:
    return HTTPException(status.HTTP_404_NOT_FOUND, f"{what} {its_id} not found")


def _conflict(reason: str) -> HTTPException:
    return HTTPException(status.HTTP_409_CONFLICT, reason)
