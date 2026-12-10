"""Test that the seed matches section 11 of the project brief and can be re-run."""

from datetime import datetime

from argon2 import PasswordHasher
from sqlalchemy import text

from app.database import engine
from app.seed import seed

PASSWORD = "test-only-password"


def read_data(connection):
    """Return everything the seed controls, except the randomly salted hashes."""

    def rows(query):
        return [tuple(row) for row in connection.execute(text(query))]

    return {
        "crew": rows("SELECT * FROM crew_member ORDER BY crew_id"),
        "users": rows("SELECT user_id, username, role, crew_id FROM app_user ORDER BY user_id"),
        "segments": rows("SELECT * FROM flight_segment ORDER BY segment_id"),
        "assignments": rows("SELECT * FROM crew_assignment ORDER BY assignment_id"),
        "other": rows(
            "SELECT (SELECT count(*) FROM assignment_audit),"
            " (SELECT count(*) FROM alert), (SELECT count(*) FROM event)"
        ),
    }


def test_seed_matches_brief_and_can_be_rerun():
    day0, day1, day2 = (2027, 1, 14), (2027, 1, 15), (2027, 1, 16)
    created_at = datetime(2026, 12, 1, 12, 0)
    expected = {
        "crew": [
            ("C001", "Ana Torres", "pilot", "MIA"),
            ("C002", "Ben Carter", "pilot", "MIA"),
            ("C003", "Maria Lopez", "flight_attendant", "MIA"),
            ("C004", "David Kim", "flight_attendant", "MIA"),
        ],
        "users": [
            (1, "scheduler1", "scheduler", None),
            (2, "ana", "crew", "C001"),
            (3, "ben", "crew", "C002"),
            (4, "maria", "crew", "C003"),
            (5, "david", "crew", "C004"),
        ],
        "segments": [
            ("S090", "SC090", "MIA", "MCO", datetime(*day0, 10, 0), datetime(*day0, 11, 0)),
            ("S091", "SC091", "MCO", "MIA", datetime(*day0, 21, 0), datetime(*day0, 22, 0)),
            ("S101", "SC101", "MIA", "ATL", datetime(*day1, 6, 0), datetime(*day1, 8, 0)),
            ("S201", "SC201", "MIA", "JFK", datetime(*day1, 14, 0), datetime(*day1, 17, 0)),
            ("S301", "SC301", "MIA", "ORD", datetime(*day2, 5, 0), datetime(*day2, 8, 30)),
            ("S401", "SC401", "MIA", "DFW", datetime(*day2, 8, 0), datetime(*day2, 11, 0)),
        ],
        "assignments": [
            (1, "C001", "S090", "suggested", True, created_at, True),
            (2, "C003", "S090", "suggested", True, created_at, True),
            (3, "C002", "S091", "suggested", True, created_at, True),
            (4, "C004", "S091", "suggested", True, created_at, True),
            (5, "C002", "S401", "suggested", True, created_at, True),
        ],
        "other": [(0, 0, 0)],
    }

    # Nothing is committed, so closing the connection restores the existing data.
    with engine.connect() as connection:
        seed(connection, PASSWORD)
        assert read_data(connection) == expected

        seed(connection, PASSWORD)
        assert read_data(connection) == expected

        # NFRSec-06: stored as hashes of the password, never as plain text.
        for (password_hash,) in connection.execute(text("SELECT password_hash FROM app_user")):
            assert PASSWORD not in password_hash
            assert PasswordHasher().verify(password_hash, PASSWORD)
