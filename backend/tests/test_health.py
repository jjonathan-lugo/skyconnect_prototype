"""Tests for GET /health. The first test needs the Compose Postgres running."""

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.database import get_session
from app.main import app

client = TestClient(app)


def test_health_returns_200_when_database_is_connected():
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok", "database": "connected"}


def test_health_returns_503_when_database_is_disconnected():
    # Nothing listens on port 1, so this is a real connection failure.
    unreachable = create_engine("postgresql+psycopg://user:password@127.0.0.1:1/none")

    def get_unreachable_session():
        with Session(unreachable) as session:
            yield session

    app.dependency_overrides[get_session] = get_unreachable_session
    try:
        response = client.get("/health")
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 503
    assert response.json() == {"status": "ok", "database": "disconnected"}
