"""Alerts API routes (FR1-02). Everyone sees only their own alerts."""

from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.alerts import service
from app.alerts.service import Alert
from app.auth.service import CurrentUser, get_current_user
from app.database import get_session

router = APIRouter(prefix="/alerts", tags=["alerts"])

LoggedInUser = Annotated[CurrentUser, Depends(get_current_user)]
DatabaseSession = Annotated[Session, Depends(get_session)]


@router.get("")
def list_own_alerts(user: LoggedInUser, session: DatabaseSession) -> list[Alert]:
    return service.get_own_alerts(session, user)


@router.post("/{alert_id}/acknowledge")
def acknowledge_alert(alert_id: int, user: LoggedInUser, session: DatabaseSession) -> Alert:
    return service.acknowledge_own_alert(session, user, alert_id)
