"""Tests for registration, login, duplicate prevention, and multi-tenant isolation."""

from __future__ import annotations

from tests.conftest import register_owner


def test_registration_login_and_me(client):
    auth = register_owner(client, email="alice@retail.com", business_name="Alice Market")
    token = auth["access_token"]
    assert auth["user"]["email"] == "alice@retail.com"
    assert len(auth["user"]["businesses"]) == 1
    assert auth["user"]["businesses"][0]["business_name"] == "Alice Market"

    me_resp = client.get("/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me_resp.status_code == 200
    assert me_resp.json()["email"] == "alice@retail.com"

    login_resp = client.post(
        "/auth/login",
        json={"email": "alice@retail.com", "password": "StrongPass123"},
    )
    assert login_resp.status_code == 200
    assert "access_token" in login_resp.json()


def test_duplicate_email_and_password_validation(client):
    register_owner(client, email="dup@retail.com")

    dup_resp = client.post(
        "/auth/register",
        json={
            "full_name": "Another Owner",
            "business_name": "Another Shop",
            "email": "dup@retail.com",
            "phone_number": "5551239999",
            "password": "StrongPass123",
            "confirm_password": "StrongPass123",
            "business_category": "Supermarket",
            "business_location": "Chicago, IL",
        },
    )
    assert dup_resp.status_code == 409

    mismatch_resp = client.post(
        "/auth/register",
        json={
            "full_name": "Mismatch User",
            "business_name": "Shop X",
            "email": "mismatch@retail.com",
            "phone_number": "5551239999",
            "password": "StrongPass123",
            "confirm_password": "DifferentPass123",
            "business_category": "Supermarket",
            "business_location": "Chicago, IL",
        },
    )
    assert mismatch_resp.status_code == 422


def test_strict_business_data_isolation(client):
    owner_a = register_owner(client, email="a@store.com", business_name="Store A")
    owner_b = register_owner(client, email="b@store.com", business_name="Store B")

    token_a = owner_a["access_token"]
    token_b = owner_b["access_token"]
    biz_a = owner_a["user"]["businesses"][0]["id"]
    biz_b = owner_b["user"]["businesses"][0]["id"]

    # Owner A creates a product and sale in Store A
    p_resp = client.post(
        "/products",
        params={"business_id": biz_a},
        headers={"Authorization": f"Bearer {token_a}"},
        json={
            "product_id": "SECRET-SKU-1",
            "product_name": "Private Espresso Beans",
            "category": "Beverages",
            "purchase_price": 5.0,
            "selling_price": 12.0,
            "current_stock": 50,
            "minimum_stock": 10,
            "lead_time": 4,
        },
    )
    assert p_resp.status_code == 201

    s_resp = client.post(
        "/sales",
        params={"business_id": biz_a},
        headers={"Authorization": f"Bearer {token_a}"},
        json={
            "order_date": "2026-12-01",
            "product_id": "SECRET-SKU-1",
            "product_name": "Private Espresso Beans",
            "category": "Beverages",
            "quantity": 3,
            "unit_price": 12.0,
        },
    )
    assert s_resp.status_code == 201

    # Owner B querying their own Store B sees zero products & zero sales
    b_sales = client.get(
        "/sales",
        params={"business_id": biz_b},
        headers={"Authorization": f"Bearer {token_b}"},
    )
    assert b_sales.status_code == 200
    assert b_sales.json() == []

    # Owner B attempting to access Store A directly is blocked with 403 Forbidden
    for endpoint in (
        "/dashboard/summary",
        "/sales",
        "/products",
        "/inventory",
        "/forecast/sales",
        "/reports/sales",
    ):
        forbidden = client.get(
            endpoint,
            params={"business_id": biz_a},
            headers={"Authorization": f"Bearer {token_b}"},
        )
        assert forbidden.status_code == 403, f"Expected 403 on {endpoint}, got {forbidden.status_code}"


def test_country_auto_currency_mapping(client):
    resp = client.post(
        "/auth/register",
        json={
            "full_name": "Priya Nair",
            "business_name": "Kochi Fresh Hub",
            "email": "priya@kochifresh.in",
            "phone_number": "+919876543210",
            "password": "StrongPass123",
            "confirm_password": "StrongPass123",
            "business_category": "Quick Commerce / Dark Store",
            "business_location": "Kochi",
            "country": "India",
        },
    )
    assert resp.status_code == 201, resp.text
    biz = resp.json()["user"]["businesses"][0]
    assert biz["currency"] == "INR"
    assert "India" in biz["location"]

    token = resp.json()["access_token"]
    dash = client.get(
        "/dashboard/summary",
        params={"business_id": biz["id"]},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert dash.status_code == 200
    assert dash.json()["business"]["currency_symbol"] == "₹"

    # Verify /api prefix rewrite compatibility (e.g. Vercel container routing)
    api_health = client.get("/api/health")
    assert api_health.status_code == 200
    assert api_health.json()["status"] == "ok"
