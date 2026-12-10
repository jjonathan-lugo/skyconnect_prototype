"""Reset the database to the synthetic data in section 11 of the project brief.

Run with: docker compose exec backend python -m app.seed
This deletes everything in the database first, including assignments made in a demo.

All times are local MIA time.
"""

import os
import sys
from datetime import datetime

from sqlalchemy import Connection, text

from app.auth.passwords import hash_password
from app.database import engine

# Fixed, so every run gives the same result.
CREATED_AT = datetime(2026, 12, 1, 12, 0)

SCHEDULER_USERNAME = "scheduler1"

# crew_id, name, role, base_location, username
CREW = [
    ("C001", "Ana Torres", "pilot", "MIA", "ana"),
    ("C002", "Ben Carter", "pilot", "MIA", "ben"),
    ("C003", "Maria Lopez", "flight_attendant", "MIA", "maria"),
    ("C004", "David Kim", "flight_attendant", "MIA", "david"),
]

# segment_id, flight_number, departure_airport, arrival_airport, departure_time, arrival_time
SEGMENTS = [
    # Day 0: history only, so every crew member has a past duty.
    ("S090", "SC090", "MIA", "MCO", datetime(2027, 1, 14, 10, 0), datetime(2027, 1, 14, 11, 0)),
    ("S091", "SC091", "MCO", "MIA", datetime(2027, 1, 14, 21, 0), datetime(2027, 1, 14, 22, 0)),
    # Day 1
    ("S101", "SC101", "MIA", "ATL", datetime(2027, 1, 15, 6, 0), datetime(2027, 1, 15, 8, 0)),
    ("S201", "SC201", "MIA", "JFK", datetime(2027, 1, 15, 14, 0), datetime(2027, 1, 15, 17, 0)),
    # Day 2
    ("S301", "SC301", "MIA", "ORD", datetime(2027, 1, 16, 5, 0), datetime(2027, 1, 16, 8, 30)),
    ("S401", "SC401", "MIA", "DFW", datetime(2027, 1, 16, 8, 0), datetime(2027, 1, 16, 11, 0)),
]

# segment_id, crew_id
ASSIGNMENTS = [
    ("S090", "C001"),
    ("S090", "C003"),
    ("S091", "C002"),
    ("S091", "C004"),
    ("S401", "C002"),  # gives S401 a pilot already
]


def seed(connection: Connection, password: str) -> None:
    """Replace all data with the seed data. The caller commits or rolls back."""
    connection.execute(
        text(
            "TRUNCATE crew_member, flight_segment, crew_assignment, assignment_audit,"
            " app_user, alert, event RESTART IDENTITY"
        )
    )

    connection.execute(
        text("INSERT INTO crew_member VALUES (:crew_id, :name, :role, :base)"),
        [
            {"crew_id": crew_id, "name": name, "role": role, "base": base}
            for crew_id, name, role, base, _ in CREW
        ],
    )

    logins = [(SCHEDULER_USERNAME, "scheduler", None)]
    logins += [(username, "crew", crew_id) for crew_id, _, _, _, username in CREW]
    connection.execute(
        text(
            "INSERT INTO app_user (username, password_hash, role, crew_id)"
            " VALUES (:username, :password_hash, :role, :crew_id)"
        ),
        [
            {
                "username": username,
                "password_hash": hash_password(password),
                "role": role,
                "crew_id": crew_id,
            }
            for username, role, crew_id in logins
        ],
    )

    connection.execute(
        text(
            "INSERT INTO flight_segment VALUES"
            " (:segment_id, :flight, :origin, :destination, :departs, :arrives)"
        ),
        [
            {
                "segment_id": segment_id,
                "flight": flight,
                "origin": origin,
                "destination": destination,
                "departs": departs,
                "arrives": arrives,
            }
            for segment_id, flight, origin, destination, departs, arrives in SEGMENTS
        ],
    )

    # NFRRel-02: this is the ONE exception to "every assignment goes through the
    # rest check". The check refuses crew with no duty history, so the first
    # duties have to be inserted directly. All other code must use the check.
    connection.execute(
        text(
            "INSERT INTO crew_assignment"
            " (crew_id, segment_id, source, rest_check_passed, created_at, is_active)"
            " VALUES (:crew_id, :segment_id, 'suggested', true, :created_at, true)"
        ),
        [
            {"crew_id": crew_id, "segment_id": segment_id, "created_at": CREATED_AT}
            for segment_id, crew_id in ASSIGNMENTS
        ],
    )


def main() -> None:
    password = os.environ.get("SEED_PASSWORD")
    if not password:
        sys.exit(
            "SEED_PASSWORD is not set. Add it to .env, run 'docker compose up -d',"
            " then try again. Nothing was changed."
        )
    with engine.begin() as connection:  # one transaction: all or nothing
        seed(connection, password)
    print("Database reset to the seed data.")


if __name__ == "__main__":
    main()
