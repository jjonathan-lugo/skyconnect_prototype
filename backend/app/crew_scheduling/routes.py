"""Crew scheduling API routes. All of them are for schedulers only."""

from typing import Annotated

from fastapi import APIRouter, Depends, status
from pydantic import BaseModel, Field, StringConstraints
from sqlalchemy.orm import Session

from app.auth.service import CurrentUser, require_scheduler
from app.crew_scheduling import service
from app.crew_scheduling.service import Assignment, Suggestion
from app.database import get_session

router = APIRouter(tags=["crew scheduling"])

Scheduler = Annotated[CurrentUser, Depends(require_scheduler)]
DatabaseSession = Annotated[Session, Depends(get_session)]
Id = Annotated[str, Field(min_length=1, max_length=100)]
Reason = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=255)]


class SuggestedAssignmentRequest(BaseModel):
    crew_id: Id
    segment_id: Id


class ManualAssignmentRequest(BaseModel):
    crew_id: Id
    segment_id: Id
    reason: Reason  # required, because picking crew by hand is an override (brief section 2)


class ReplacementRequest(BaseModel):
    crew_id: Id
    reason: Reason


# FR3-01
@router.get("/segments/{segment_id}/suggestions")
def list_suggestions(
    segment_id: str, user: Scheduler, session: DatabaseSession
) -> list[Suggestion]:
    return service.suggest_crew(session, segment_id)


# FR3-01
@router.post("/assignments/suggested", status_code=status.HTTP_201_CREATED)
def create_suggested_assignment(
    request: SuggestedAssignmentRequest, user: Scheduler, session: DatabaseSession
) -> Assignment:
    return service.assign_suggested(session, user, request.crew_id, request.segment_id)


# FR3-02
@router.post("/assignments", status_code=status.HTTP_201_CREATED)
def create_manual_assignment(
    request: ManualAssignmentRequest, user: Scheduler, session: DatabaseSession
) -> Assignment:
    return service.assign_manually(
        session, user, request.crew_id, request.segment_id, request.reason
    )


# FR3-02
@router.post("/assignments/{assignment_id}/replace", status_code=status.HTTP_201_CREATED)
def replace_assignment(
    assignment_id: int, request: ReplacementRequest, user: Scheduler, session: DatabaseSession
) -> Assignment:
    return service.replace_assignment(
        session, user, assignment_id, request.crew_id, request.reason
    )
