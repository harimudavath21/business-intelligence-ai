import os
import subprocess
import sys

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from backend.main import app
from backend.database import Base, get_db


@pytest.fixture
def api_client(monkeypatch):
    import backend.auth as auth

    monkeypatch.setattr(
        auth,
        "JWT_SECRET_KEY",
        "test-only-signing-key-with-at-least-32-bytes",
    )
    test_engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    TestingSessionLocal = sessionmaker(
        autocommit=False,
        autoflush=False,
        bind=test_engine,
    )
    Base.metadata.create_all(bind=test_engine)

    def override_get_db():
        db = TestingSessionLocal()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    try:
        yield TestClient(app)
    finally:
        app.dependency_overrides.clear()
        Base.metadata.drop_all(bind=test_engine)
        test_engine.dispose()


def create_owner(client, email):
    response = client.post(
        "/auth/register",
        json={
            "full_name": "Test Owner",
            "email": email,
            "password": "test-password-123",
        },
    )
    assert response.status_code == 201
    login = client.post(
        "/auth/login",
        json={"email": email, "password": "test-password-123"},
    )
    assert login.status_code == 200
    return login.json()["access_token"]


def create_business(client, token, name="Test Shop"):
    response = client.post(
        "/businesses",
        headers={"Authorization": f"Bearer {token}"},
        json={
            "business_name": name,
            "industry": "Retail",
            "business_type": "Shop",
            "country": "India",
            "currency": "INR",
            "timezone": "Asia/Kolkata",
        },
    )
    assert response.status_code == 201
    return response.json()["id"]


def test_home_endpoint(api_client):
    response = api_client.get("/")
    assert response.status_code == 200
    assert "running" in response.json()["message"].lower()


def test_health_endpoint(api_client):
    response = api_client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "healthy"


def test_vercel_api_prefix_health_route(api_client):
    response = api_client.get("/api/health")
    assert response.status_code == 200
    assert response.json()["status"] == "healthy"


def test_cloud_run_rejects_ephemeral_sqlite_database():
    environment = os.environ.copy()
    environment.update(
        {
            "DATABASE_URL": "sqlite://",
            "K_SERVICE": "test-service",
        }
    )

    result = subprocess.run(
        [sys.executable, "-c", "import backend.database"],
        capture_output=True,
        text=True,
        env=environment,
        check=False,
    )

    assert result.returncode != 0
    assert "Cloud Run requires a persistent PostgreSQL" in result.stderr


def test_sales_requires_authentication(api_client):
    response = api_client.get("/sales?business_id=1")
    assert response.status_code in {401, 403}


def test_events_requires_authentication(api_client):
    response = api_client.get("/events?business_id=1")
    assert response.status_code in {401, 403}


def test_user_can_register_login_and_fetch_profile(api_client):
    token = create_owner(api_client, "owner@example.test")
    response = api_client.get(
        "/auth/me",
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 200
    assert response.json()["email"] == "owner@example.test"


def test_password_recovery_sends_and_consumes_one_time_otp(
    api_client,
    monkeypatch,
):
    import backend.main as auth_routes

    delivered = []

    def fake_send_email(email, subject, body):
        delivered.append((email, subject, body))
        return True, "sent"

    monkeypatch.setattr(auth_routes, "send_email", fake_send_email)
    create_owner(api_client, "recover@example.test")

    requested = api_client.post(
        "/auth/forgot-password",
        json={"email": "RECOVER@example.test"},
    )
    assert requested.status_code == 202
    assert "If an account exists" in requested.json()["message"]
    assert len(delivered) == 1
    otp = delivered[0][2].split("is ")[1].split(".")[0]
    assert len(otp) == 6 and otp.isdigit()

    reset = api_client.post(
        "/auth/reset-password",
        json={
            "email": "recover@example.test",
            "otp": otp,
            "new_password": "updated-password-456",
        },
    )
    assert reset.status_code == 200

    old_password_login = api_client.post(
        "/auth/login",
        json={
            "email": "recover@example.test",
            "password": "test-password-123",
        },
    )
    assert old_password_login.status_code == 401

    new_password_login = api_client.post(
        "/auth/login",
        json={
            "email": "recover@example.test",
            "password": "updated-password-456",
        },
    )
    assert new_password_login.status_code == 200

    reused_code = api_client.post(
        "/auth/reset-password",
        json={
            "email": "recover@example.test",
            "otp": otp,
            "new_password": "another-password-789",
        },
    )
    assert reused_code.status_code == 400


def test_password_recovery_code_expires_after_five_minutes(
    api_client,
    monkeypatch,
):
    from datetime import datetime, timedelta, timezone

    import backend.main as auth_routes
    from database.models import PasswordResetOTP

    delivered = []

    def fake_send_email(email, subject, body):
        delivered.append(body)
        return True, "sent"

    monkeypatch.setattr(auth_routes, "send_email", fake_send_email)
    create_owner(api_client, "expired@example.test")
    api_client.post(
        "/auth/forgot-password",
        json={"email": "expired@example.test"},
    )
    otp = delivered[0].split("is ")[1].split(".")[0]

    override = app.dependency_overrides[get_db]
    db = next(override())
    try:
        record = db.query(PasswordResetOTP).one()
        created_at = record.created_at
        expires_at = record.expires_at
        if created_at.tzinfo is None:
            created_at = created_at.replace(tzinfo=timezone.utc)
        if expires_at.tzinfo is None:
            expires_at = expires_at.replace(tzinfo=timezone.utc)
        assert 299 <= (expires_at - created_at).total_seconds() <= 300

        record.expires_at = datetime.now(timezone.utc) - timedelta(seconds=1)
        db.commit()
    finally:
        db.close()

    response = api_client.post(
        "/auth/reset-password",
        json={
            "email": "expired@example.test",
            "otp": otp,
            "new_password": "updated-password-456",
        },
    )
    assert response.status_code == 400

    old_password_login = api_client.post(
        "/auth/login",
        json={
            "email": "expired@example.test",
            "password": "test-password-123",
        },
    )
    assert old_password_login.status_code == 200


def test_user_cannot_access_another_owners_business(api_client):
    owner_token = create_owner(api_client, "first@example.test")
    other_token = create_owner(api_client, "second@example.test")
    business_id = create_business(api_client, owner_token)

    response = api_client.get(
        f"/businesses/{business_id}",
        headers={"Authorization": f"Bearer {other_token}"},
    )

    assert response.status_code == 404


def test_owner_can_save_per_business_notification_settings(api_client):
    token = create_owner(api_client, "settings@example.test")
    business_id = create_business(api_client, token)
    headers = {"Authorization": f"Bearer {token}"}

    response = api_client.put(
        f"/notifications/settings?business_id={business_id}",
        headers=headers,
        json={
            "email_enabled": True,
            "notification_email": "alerts@example.test",
            "sms_enabled": True,
            "sms_recipient_phone": "+15555550123",
            "whatsapp_enabled": True,
            "whatsapp_recipient_phone": "+15555550124",
            "low_stock_threshold": 6,
        },
    )

    assert response.status_code == 200
    assert response.json()["low_stock_threshold"] == 6
    assert response.json()["sms_enabled"] is True

    saved = api_client.get(
        f"/notifications/settings?business_id={business_id}",
        headers=headers,
    )
    assert saved.status_code == 200
    assert saved.json()["notification_email"] == "alerts@example.test"

    other_token = create_owner(api_client, "other-settings@example.test")
    unauthorized = api_client.get(
        f"/notifications/settings?business_id={business_id}",
        headers={"Authorization": f"Bearer {other_token}"},
    )
    assert unauthorized.status_code == 404


def test_inventory_upload_creates_and_deduplicates_stock_alerts(
    api_client,
    monkeypatch,
):
    import backend.routes.inventory as inventory_route

    deliveries = []

    def fake_email(email, title, message):
        deliveries.append((email, title, message))
        return True, "sent"

    monkeypatch.setattr(inventory_route, "send_email", fake_email)
    token = create_owner(api_client, "stock@example.test")
    business_id = create_business(api_client, token)
    headers = {"Authorization": f"Bearer {token}"}
    payload = [
        {
            "product_id": "P-OUT",
            "product_name": "Out",
            "current_stock": 0,
        },
        {
            "product_id": "P-LOW",
            "product_name": "Low",
            "current_stock": 4,
        },
        {
            "product_id": "P-OK",
            "product_name": "Okay",
            "current_stock": 30,
        },
    ]

    first = api_client.post(
        f"/inventory/upload?business_id={business_id}",
        headers=headers,
        json=payload,
    )
    assert first.status_code == 200

    alerts = api_client.get(
        f"/notifications?business_id={business_id}&category=Inventory",
        headers=headers,
    )
    assert alerts.status_code == 200
    assert {item["severity"] for item in alerts.json()} == {
        "Critical",
        "High",
    }
    assert len(deliveries) == 2

    second = api_client.post(
        f"/inventory/upload?business_id={business_id}",
        headers=headers,
        json=payload,
    )
    assert second.status_code == 200

    alerts_after_repeat = api_client.get(
        f"/notifications?business_id={business_id}&category=Inventory",
        headers=headers,
    )
    assert len(alerts_after_repeat.json()) == 2
    assert len(deliveries) == 2
