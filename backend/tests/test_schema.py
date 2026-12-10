"""Tests for rules enforced by the database. Needs the Compose Postgres running."""

import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from app.database import engine

INSERT_ASSIGNMENT = text(
    "INSERT INTO crew_assignment"
    " (crew_id, segment_id, source, rest_check_passed, created_at)"
    " VALUES ('TEST-CREW', 'TEST-SEGMENT', 'suggested', :passed, now())"
)


# NFRRel-02
def test_database_rejects_assignment_that_failed_rest_check():
    with engine.connect() as connection:
        # Nothing is committed, so closing the connection removes the test rows.
        connection.execute(
            text("INSERT INTO crew_member VALUES ('TEST-CREW', 'Test', 'pilot', 'MIA')")
        )
        connection.execute(
            text(
                "INSERT INTO flight_segment VALUES ('TEST-SEGMENT', 'SC1', 'MIA', 'ATL',"
                " '2026-01-01 08:00', '2026-01-01 10:00')"
            )
        )

        with pytest.raises(IntegrityError) as error, connection.begin_nested():
            connection.execute(INSERT_ASSIGNMENT, {"passed": False})
        assert "crew_assignment_rest_check_passed_check" in str(error.value)

        # The same row is accepted when the check passed.
        connection.execute(INSERT_ASSIGNMENT, {"passed": True})
