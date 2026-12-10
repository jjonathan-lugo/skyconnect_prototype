"""Shared fixtures."""

import pytest
from sqlalchemy import text

from app.auth.service import create_token
from app.database import engine
from tests.helpers import CREW, EXISTING, SEGMENTS, delete_test_data, make_client


@pytest.fixture
def tokens():
    """Create the test data and return login tokens for a scheduler, Ana, and Ben."""
    delete_test_data()
    with engine.begin() as connection:
        connection.execute(
            text("INSERT INTO crew_member VALUES (:id, :name, :role, 'MIA')"),
            [{"id": f"TEST-{n}", "name": n.title(), "role": r} for n, r in CREW.items()],
        )
        connection.execute(
            text("INSERT INTO flight_segment VALUES (:id, :flight, 'MIA', 'ATL', :dep, :arr)"),
            [
                {"id": f"TEST-{s}", "flight": s, "dep": dep, "arr": arr}
                for s, (dep, arr) in SEGMENTS.items()
            ],
        )
        connection.execute(
            text(
                "INSERT INTO crew_assignment"
                " (crew_id, segment_id, source, rest_check_passed, created_at)"
                " VALUES (:crew, :segment, 'suggested', true, now())"
            ),
            [{"crew": f"TEST-{c}", "segment": f"TEST-{s}"} for c, s in EXISTING],
        )
        users = connection.execute(
            text(
                "INSERT INTO app_user (username, password_hash, role, crew_id) VALUES"
                " ('test-scheduler', 'unused', 'scheduler', NULL),"
                " ('test-ana', 'unused', 'crew', 'TEST-ANA'),"
                " ('test-ben', 'unused', 'crew', 'TEST-BEN') RETURNING username, user_id"
            )
        )
        tokens = {username: create_token(user_id) for username, user_id in users}
    yield tokens
    delete_test_data()


@pytest.fixture
def scheduler(tokens):
    return make_client(tokens["test-scheduler"])


@pytest.fixture
def ana(tokens):
    return make_client(tokens["test-ana"])


@pytest.fixture
def ben(tokens):
    return make_client(tokens["test-ben"])
