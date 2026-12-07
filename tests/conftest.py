"""Pytest fixtures for isolated database, FastAPI TestClient, and ML artifact directory."""

from __future__ import annotations

import os
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker

from config.settings import get_settings
from database.connection import Base, get_db
from backend.main import app


@pytest.fixture(scope="function")
def test_db_session(tmp_path: Path, monkeypatch):
    """Create a fresh SQLite DB and isolated ML artifacts directory per test."""
    db_file = tmp_path / "test_bi.db"
    artifacts_dir = tmp_path / "artifacts"
    artifacts_dir.mkdir(parents=True, exist_ok=True)

    monkeypatch.setenv("MODEL_ARTIFACTS_DIR", str(artifacts_dir))
    get_settings.cache_clear()

    engine = create_engine(
        f"sqlite:///{db_file.as_posix()}",
        connect_args={"check_same_thread": False},
    )

    @event.listens_for(engine, "connect")
    def _fk_on(dbapi_connection, _conn_record):
        cur = dbapi_connection.cursor()
        cur.execute("PRAGMA foreign_keys=ON")
        cur.close()

    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    import database.models  # noqa: F401

    Base.metadata.create_all(bind=engine)

    def _override_get_db():
        db = TestingSessionLocal()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = _override_get_db
    yield TestingSessionLocal
    app.dependency_overrides.clear()
    engine.dispose()
    get_settings.cache_clear()


@pytest.fixture(scope="function")
def client(test_db_session):
    """FastAPI TestClient backed by isolated test database."""
    with TestClient(app) as c:
        yield c


def register_owner(
    client: TestClient,
    email: str = "owner1@example.com",
    business_name: str = "FreshMart",
    password: str = "StrongPass123",
) -> dict:
    """Helper to register a business owner and return auth response payload."""
    resp = client.post(
        "/auth/register",
        json={
            "full_name": "Test Owner",
            "business_name": business_name,
            "email": email,
            "phone_number": "+15551234567",
            "password": password,
            "confirm_password": password,
            "business_category": "Grocery Store",
            "business_location": "Austin, TX",
            "currency": "USD",
        },
    )
    assert resp.status_code == 201, resp.text
    return resp.json()
