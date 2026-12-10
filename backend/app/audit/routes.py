"""Audit API routes (NFRSec-06). Schedulers only."""

from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.audit import service
from app.audit.service import AuditEntry
from app.auth.service import require_scheduler
from app.database import get_session

router = APIRouter(tags=["audit"])


@router.get("/audit-log", dependencies=[Depends(require_scheduler)])
def view_audit_log(session: Annotated[Session, Depends(get_session)]) -> list[AuditEntry]:
    return service.get_audit_log(session)
