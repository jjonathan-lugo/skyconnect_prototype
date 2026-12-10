"""Shared test data and helpers.

Tests use temporary TEST- rows with the same times as the seed data in section 11 of
the brief. The fixtures in conftest.py create them and delete them afterward.
"""

from fastapi.testclient import TestClient
from sqlalchemy import text

from app.auth.middleware import COOKIE_NAME
from app.database import engine
from app.main import app

# segment: (departure, arrival)
SEGMENTS = {
    "S090": ("2027-01-14 10:00", "2027-01-14 11:00"),
    "S091": ("2027-01-14 21:00", "2027-01-14 22:00"),
    "S101": ("2027-01-15 06:00", "2027-01-15 08:00"),
    "S201": ("2027-01-15 14:00", "2027-01-15 17:00"),
    "S301": ("2027-01-16 05:00", "2027-01-16 08:30"),
    "S401": ("2027-01-16 08:00", "2027-01-16 11:00"),
    # Extra flights for cases the seed data does not cover.
    "TEN-HOURS": ("2027-01-15 08:00", "2027-01-15 09:00"),  # exactly 10h after S091
    "ALMOST-TEN": ("2027-01-15 07:59", "2027-01-15 09:00"),  # 9h 59m after S091
}
CREW = {
    "ANA": "pilot",
    "BEN": "pilot",
    "MARIA": "flight_attendant",
    "NEW": "flight_attendant",  # no duty history
    "LATER": "flight_attendant",  # only has a duty after the other flights
}
EXISTING = [("ANA", "S090"), ("MARIA", "S090"), ("BEN", "S091"), ("BEN", "S401"), ("LATER", "S401")]


def delete_test_data():
    with engine.begin() as connection:
        for statement in (
            "DELETE FROM assignment_audit WHERE assignment_id IN"
            " (SELECT assignment_id FROM crew_assignment WHERE crew_id LIKE 'TEST-%')",
            "DELETE FROM event WHERE payload->>'crew_id' LIKE 'TEST-%'",
            "DELETE FROM crew_assignment WHERE crew_id LIKE 'TEST-%'",
            "DELETE FROM alert WHERE recipient_user_id IN"
            " (SELECT user_id FROM app_user WHERE username LIKE 'test-%')",
            "DELETE FROM app_user WHERE username LIKE 'test-%'",
            "DELETE FROM crew_member WHERE crew_id LIKE 'TEST-%'",
            "DELETE FROM flight_segment WHERE segment_id LIKE 'TEST-%'",
        ):
            connection.execute(text(statement))


def make_client(token, **options):
    client = TestClient(app, **options)
    client.cookies.set(COOKIE_NAME, token)
    return client


def assign(client, crew, segment, reason="Test reason"):
    body = {"crew_id": f"TEST-{crew}", "segment_id": f"TEST-{segment}", "reason": reason}
    return client.post("/assignments", json=body)


def assignment_id(crew, segment):
    with engine.connect() as connection:
        return connection.execute(
            text(
                "SELECT assignment_id FROM crew_assignment"
                " WHERE crew_id = :crew AND segment_id = :segment AND is_active"
            ),
            {"crew": f"TEST-{crew}", "segment": f"TEST-{segment}"},
        ).scalar_one()


def replace(client, old_id, crew, reason="Test reason"):
    body = {"crew_id": f"TEST-{crew}", "reason": reason}
    return client.post(f"/assignments/{old_id}/replace", json=body)


def saved_rows():
    """Return the test assignments, audit rows, and events now in the database."""
    with engine.connect() as connection:
        return [
            [tuple(row) for row in connection.execute(text(query))]
            for query in (
                "SELECT crew_id, segment_id, source, rest_check_passed, is_active"
                " FROM crew_assignment WHERE crew_id LIKE 'TEST-%' ORDER BY assignment_id",
                "SELECT a.crew_id, a.segment_id, u.changed_by, u.change_reason"
                " FROM assignment_audit u JOIN crew_assignment a USING (assignment_id)"
                " WHERE a.crew_id LIKE 'TEST-%' ORDER BY audit_id",
                "SELECT type, payload->>'crew_id', payload->>'segment_id'"
                " FROM event WHERE payload->>'crew_id' LIKE 'TEST-%' ORDER BY event_id",
            )
        ]
