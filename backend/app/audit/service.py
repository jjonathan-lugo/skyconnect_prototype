"""Audit service logic (NFRSec-06)."""

from datetime import datetime

from pydantic import BaseModel, ConfigDict
from sqlalchemy.orm import Session

from app.audit import repository


class AuditEntry(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    audit_id: int
    changed_at: datetime
    changed_by: str
    change_reason: str | None
    assignment_id: int
    crew_id: str
    crew_name: str
    segment_id: str
    flight_number: str
    source: str
    is_active: bool


def get_audit_log(session: Session) -> list[AuditEntry]:
    return [AuditEntry.model_validate(row) for row in repository.get_audit_log(session)]
