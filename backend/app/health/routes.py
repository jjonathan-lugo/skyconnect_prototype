"""Health API route. Public: brief section 9 exempts it from authentication."""

from typing import Annotated

from fastapi import APIRouter, Depends, Response, status
from sqlalchemy.orm import Session

from app.database import get_session
from app.health import service
from app.health.service import HealthStatus

router = APIRouter(tags=["health"])


@router.get(
    "/health",
    responses={503: {"model": HealthStatus, "description": "Database disconnected"}},
)
def get_health(
    response: Response, session: Annotated[Session, Depends(get_session)]
) -> HealthStatus:
    health = service.check_health(session)
    if health.database == "disconnected":
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    return health
