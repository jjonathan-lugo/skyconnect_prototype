"""Crew scheduling data access. All times are local MIA time."""

from collections.abc import Sequence

from sqlalchemy import Row, text
from sqlalchemy.orm import Session


def get_segment(session: Session, segment_id: str) -> Row | None:
    return session.execute(
        text("SELECT * FROM flight_segment WHERE segment_id = :segment_id"),
        {"segment_id": segment_id},
    ).one_or_none()


def get_all_crew(session: Session) -> Sequence[Row]:
    return session.execute(text("SELECT * FROM crew_member ORDER BY crew_id")).all()


def get_crew_member(session: Session, crew_id: str) -> Row | None:
    return session.execute(
        text("SELECT * FROM crew_member WHERE crew_id = :crew_id"), {"crew_id": crew_id}
    ).one_or_none()


def get_all_segments(session: Session) -> Sequence[Row]:
    return session.execute(
        text("SELECT * FROM flight_segment ORDER BY departure_time, segment_id")
    ).all()


def get_active_assignments(session: Session, crew_id: str | None = None) -> Sequence[Row]:
    """Return active assignments with crew and flight details, for one person or everyone."""
    return session.execute(
        text(
            "SELECT a.assignment_id, a.source, c.crew_id, c.name AS crew_name,"
            " c.role AS crew_role, s.*"
            " FROM crew_assignment a"
            " JOIN crew_member c USING (crew_id)"
            " JOIN flight_segment s USING (segment_id)"
            " WHERE a.is_active"
            " AND (CAST(:crew_id AS VARCHAR) IS NULL OR a.crew_id = :crew_id)"
            " ORDER BY s.departure_time, a.assignment_id"
        ),
        {"crew_id": crew_id},
    ).all()


def get_assignment(session: Session, assignment_id: int) -> Row | None:
    return session.execute(
        text("SELECT * FROM crew_assignment WHERE assignment_id = :assignment_id"),
        {"assignment_id": assignment_id},
    ).one_or_none()


def lock_segment(session: Session, segment_id: str) -> Row | None:
    """Get a segment and make other requests for it wait until this one finishes."""
    return session.execute(
        text("SELECT * FROM flight_segment WHERE segment_id = :segment_id FOR UPDATE"),
        {"segment_id": segment_id},
    ).one_or_none()


def lock_crew_member(session: Session, crew_id: str) -> Row | None:
    """Get a crew member and make other requests for them wait until this one finishes."""
    return session.execute(
        text("SELECT * FROM crew_member WHERE crew_id = :crew_id FOR UPDATE"),
        {"crew_id": crew_id},
    ).one_or_none()


def get_active_duties(session: Session, crew_id: str) -> Sequence[Row]:
    """Return the segments the crew member is actively assigned to, in time order."""
    return session.execute(
        text(
            "SELECT s.segment_id, s.flight_number, s.departure_time, s.arrival_time"
            " FROM crew_assignment a JOIN flight_segment s USING (segment_id)"
            " WHERE a.crew_id = :crew_id AND a.is_active"
            " ORDER BY s.departure_time"
        ),
        {"crew_id": crew_id},
    ).all()


def get_active_pilot_name(session: Session, segment_id: str) -> str | None:
    return session.execute(
        text(
            "SELECT c.name FROM crew_assignment a JOIN crew_member c USING (crew_id)"
            " WHERE a.segment_id = :segment_id AND a.is_active AND c.role = 'pilot'"
            " LIMIT 1"
        ),
        {"segment_id": segment_id},
    ).scalar_one_or_none()


def insert_assignment(session: Session, crew_id: str, segment_id: str, source: str) -> Row:
    """Save an assignment. Call this only after check_rest has passed."""
    return session.execute(
        text(
            "INSERT INTO crew_assignment"
            " (crew_id, segment_id, source, rest_check_passed, created_at)"
            " VALUES (:crew_id, :segment_id, :source, true,"
            " now() AT TIME ZONE 'America/New_York')"
            " RETURNING *"
        ),
        {"crew_id": crew_id, "segment_id": segment_id, "source": source},
    ).one()


def deactivate_assignment(session: Session, assignment_id: int) -> bool:
    """Mark an assignment inactive. Returns False if it was already inactive."""
    result = session.execute(
        text(
            "UPDATE crew_assignment SET is_active = false"
            " WHERE assignment_id = :assignment_id AND is_active RETURNING assignment_id"
        ),
        {"assignment_id": assignment_id},
    )
    return result.one_or_none() is not None
