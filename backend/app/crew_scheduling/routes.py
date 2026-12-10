"""Crew scheduling API routes."""

from typing import Annotated

from fastapi import APIRouter, Depends, status
from pydantic import BaseModel, Field, StringConstraints
from sqlalchemy.orm import Session

from app.auth.service import CurrentUser, require_scheduler
from app.crew_scheduling import service
from app.crew_scheduling.service import Assignment
from app.database import get_session

router = APIRouter(tags=["crew scheduling"])


class ManualAssignmentRequest(BaseModel):
    crew_id: str = Field(min_length=1, max_length=100)
    segment_id: str = Field(min_length=1, max_length=100)
    # Required, because picking crew by hand is an override (brief section 2).
    reason: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1, max_length=255)
    ]


# FR3-01, FR3-02
@router.post("/assignments", status_code=status.HTTP_201_CREATED)
def create_manual_assignment(
    request: ManualAssignmentRequest,
    user: Annotated[CurrentUser, Depends(require_scheduler)],
    session: Annotated[Session, Depends(get_session)],
) -> Assignment:
    return service.assign_manually(
        session, user, request.crew_id, request.segment_id, request.reason
    )
