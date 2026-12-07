"""Tests for dashboard KPIs, sales analytics, inventory intelligence, and report exports."""

from __future__ import annotations

from tests.conftest import register_owner


def test_sample_data_dashboard_analytics_inventory_and_reports(client):
    owner = register_owner(client, email="ops@mart.com", business_name="OpsMart")
    token = owner["access_token"]
    biz_id = owner["user"]["businesses"][0]["id"]
    headers = {"Authorization": f"Bearer {token}"}

    # Load 14-month sample dataset
    load_resp = client.post("/data/load-sample", params={"business_id": biz_id}, headers=headers)
    assert load_resp.status_code == 200, load_resp.text
    assert load_resp.json()["sales"]["inserted_rows"] > 10000

    # Dashboard summary & revenue
    dash = client.get("/dashboard/summary", params={"business_id": biz_id}, headers=headers)
    assert dash.status_code == 200
    kpis = dash.json()["kpis"]
    assert kpis["total_revenue"] > 0
    assert kpis["total_orders"] > 0
    assert kpis["total_products"] == 16
    assert kpis["total_profit"] > 0
    assert len(dash.json()["ai_insights"]) >= 3

    rev = client.get("/dashboard/revenue", params={"business_id": biz_id}, headers=headers)
    assert rev.status_code == 200
    assert len(rev.json()["by_weekday"]) == 7

    # Sales analytics
    sa = client.get("/sales/analytics", params={"business_id": biz_id}, headers=headers)
    assert sa.status_code == 200
    assert len(sa.json()["monthly"]) >= 12

    # Inventory alerts (SKU-102 is 0 stock in sample catalog -> Out of Stock)
    inv = client.get("/inventory/alerts", params={"business_id": biz_id}, headers=headers)
    assert inv.status_code == 200
    alerts = inv.json()["alerts"]
    assert any(a["product_id"] == "SKU-102" and a["status"] == "Out of Stock" for a in alerts)
    assert any(a["status"] == "Overstocked" for a in alerts)

    # Stock adjustment updates stock level
    adj = client.post(
        "/inventory",
        params={"business_id": biz_id},
        headers=headers,
        json={"product_id": "SKU-102", "stock_in": 60, "notes": "Morning bakery delivery"},
    )
    assert adj.status_code == 201
    assert adj.json()["available_stock"] == 60.0

    # Reports CSV & Excel
    r_csv = client.get("/reports/sales", params={"business_id": biz_id, "format": "csv"}, headers=headers)
    assert r_csv.status_code == 200
    assert "transaction_id" in r_csv.text

    r_xlsx = client.get("/reports/summary", params={"business_id": biz_id}, headers=headers)
    assert r_xlsx.status_code == 200
    assert len(r_xlsx.content) > 1000
