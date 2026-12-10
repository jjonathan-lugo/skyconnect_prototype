"""Health service logic."""

import logging
from typing import Literal

from pydantic import BaseModel
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.health import repository

logger = logging.getLogger(__name__)


class HealthStatus(BaseModel):
    status: Literal["ok"] = "ok"  # the backend itself is running
    database: Literal["connected", "disconnected"]


def check_health(session: Session) -> HealthStatus:
    try:
        repository.ping(session)
    except SQLAlchemyError as error:
        # The details stay in the server log; the client only sees "disconnected".
        logger.warning("Database health check failed: %s", error)
        return HealthStatus(database="disconnected")
    return HealthStatus(database="connected")
