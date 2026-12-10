"""Tests for login, the login middleware, and the permission checks (NFRSec-06)."""

from datetime import timedelta

import jwt
import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient
from sqlalchemy import text

from app.auth.middleware import COOKIE_NAME
from app.auth.passwords import hash_password
from app.auth.service import (
    CurrentUser,
    create_token,
    require_own_crew_data,
    require_scheduler,
)
from app.database import engine
from app.main import app

PASSWORD = "test-only-password"


def delete_test_users():
    with engine.begin() as connection:
        connection.execute(text("DELETE FROM app_user WHERE username LIKE 'test-%'"))
        connection.execute(text("DELETE FROM crew_member WHERE crew_id = 'TEST-CREW'"))


@pytest.fixture
def users():
    """Create temporary users, so the tests do not depend on the seed data."""
    delete_test_users()
    with engine.begin() as connection:
        connection.execute(
            text("INSERT INTO crew_member VALUES ('TEST-CREW', 'Test', 'pilot', 'MIA')")
        )
        rows = connection.execute(
            text(
                "INSERT INTO app_user (username, password_hash, role, crew_id) VALUES"
                " ('test-scheduler', :hash, 'scheduler', NULL),"
                " ('test-crew', :hash, 'crew', 'TEST-CREW')"
                " RETURNING username, user_id"
            ),
            {"hash": hash_password(PASSWORD)},
        )
        user_ids = {username: user_id for username, user_id in rows}
    yield user_ids
    delete_test_users()


@pytest.fixture
def client():
    return TestClient(app)


def log_in(client, username, password=PASSWORD):
    return client.post("/auth/login", json={"username": username, "password": password})


@pytest.mark.parametrize(
    ("username", "role", "crew_id"),
    [("test-scheduler", "scheduler", None), ("test-crew", "crew", "TEST-CREW")],
)
def test_user_can_log_in_and_call_me(client, users, username, role, crew_id):
    expected = {"username": username, "role": role, "crew_id": crew_id}

    login = log_in(client, username)
    assert login.status_code == 200
    assert login.json() == expected
    cookie = login.headers["set-cookie"].lower()
    assert "httponly" in cookie and "samesite=strict" in cookie and "max-age=28800" in cookie

    me = client.get("/auth/me")
    assert me.status_code == 200
    assert me.json() == expected


def test_wrong_username_and_wrong_password_give_the_same_error(client, users):
    wrong_password = log_in(client, "test-crew", "wrong")
    wrong_username = log_in(client, "test-nobody")

    assert wrong_password.status_code == wrong_username.status_code == 401
    assert wrong_password.json() == wrong_username.json()
    assert COOKIE_NAME not in client.cookies


@pytest.mark.parametrize("path", ["/auth/me", "/redoc", "/not-a-route"])
def test_routes_need_login(client, path):
    assert client.get(path).status_code == 401


@pytest.mark.parametrize("path", ["/health", "/docs", "/openapi.json"])
def test_public_routes_do_not_need_login(client, path):
    assert client.get(path).status_code == 200


def test_logout_clears_the_login(client, users):
    log_in(client, "test-crew")
    assert client.get("/auth/me").status_code == 200

    assert client.post("/auth/logout").status_code == 204

    assert COOKIE_NAME not in client.cookies
    assert client.get("/auth/me").status_code == 401
    assert client.post("/auth/logout").status_code == 401  # needs a login, like other routes


def test_bad_tokens_are_rejected(client, users):
    user_id = users["test-scheduler"]
    expired = create_token(user_id, timedelta(seconds=-1))
    forged = jwt.encode({"sub": str(user_id), "exp": 9999999999}, "x" * 32, algorithm="HS256")

    for token in (expired, forged, "not-a-token"):
        response = client.get("/auth/me", headers={"Cookie": f"{COOKIE_NAME}={token}"})
        assert response.status_code == 401


def test_invalid_input_returns_400_without_repeating_it(client):
    response = client.post("/auth/login", json={"password": PASSWORD})

    assert response.status_code == 400
    assert "username" in response.json()["detail"]
    assert PASSWORD not in response.text


SCHEDULER = CurrentUser(user_id=1, username="s", role="scheduler", crew_id=None)
CREW = CurrentUser(user_id=2, username="c", role="crew", crew_id="C1")


def test_require_scheduler():
    assert require_scheduler(SCHEDULER) == SCHEDULER
    with pytest.raises(HTTPException) as error:
        require_scheduler(CREW)
    assert error.value.status_code == 403


def test_require_own_crew_data():
    require_own_crew_data(CREW, "C1")
    require_own_crew_data(SCHEDULER, "C1")
    with pytest.raises(HTTPException) as error:
        require_own_crew_data(CREW, "C2")
    assert error.value.status_code == 403
