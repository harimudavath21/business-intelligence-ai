"""End-to-end API tests for forecasting endpoints, product CRUD, and business management."""

from __future__ import annotations

from tests.conftest import register_owner


def test_forecast_endpoints_and_product_crud(client):
    owner = register_owner(client, email="fcapi@store.com", business_name="ForecastMart")
    token = owner["access_token"]
    biz_id = owner["user"]["businesses"][0]["id"]
    headers = {"Authorization": f"Bearer {token}"}

    # Load 14-month sample dataset
    res = client.post("/data/load-sample", params={"business_id": biz_id}, headers=headers)
    assert res.status_code == 200

    # Sales forecast (30d)
    fc_sales = client.get(
        "/forecast/sales",
        params={"business_id": biz_id, "horizon_days": 30},
        headers=headers,
    )
    assert fc_sales.status_code == 200, fc_sales.text
    fc_body = fc_sales.json()
    assert fc_body["sufficient_data"] is True
    assert len(fc_body["forecasts"]) == 30
    assert len(fc_body["weekday_comparison"]) == 7

    # Demand forecast
    fc_demand = client.get(
        "/forecast/demand",
        params={"business_id": biz_id, "horizon_days": 30},
        headers=headers,
    )
    assert fc_demand.status_code == 200
    assert fc_demand.json()["sufficient_data"] is True
    assert len(fc_demand.json()["products"]) == 16

    # Evaluation & retrain
    ev = client.get("/forecast/evaluation", params={"business_id": biz_id}, headers=headers)
    assert ev.status_code == 200
    assert len(ev.json()["comparison"]) == 4

    retrain = client.post("/forecast/retrain", params={"business_id": biz_id}, headers=headers)
    assert retrain.status_code == 200
    assert retrain.json()["best_model"] is not None

    # Product CRUD
    create_p = client.post(
        "/products",
        params={"business_id": biz_id},
        headers=headers,
        json={
            "product_id": "NEW-999",
            "product_name": "Kombucha Berry 330ml",
            "category": "Beverages",
            "purchase_price": 1.5,
            "selling_price": 3.5,
            "current_stock": 30,
            "minimum_stock": 10,
            "lead_time": 4,
        },
    )
    assert create_p.status_code == 201

    upd_p = client.put(
        "/products/NEW-999",
        params={"business_id": biz_id},
        headers=headers,
        json={"current_stock": 55},
    )
    assert upd_p.status_code == 200
    assert upd_p.json()["current_stock"] == 55.0

    del_p = client.delete("/products/NEW-999", params={"business_id": biz_id}, headers=headers)
    assert del_p.status_code == 200

    # Add second business under same owner and verify isolation
    biz2 = client.post(
        "/businesses",
        headers=headers,
        json={
            "business_name": "Second Branch",
            "category": "Dark Store",
            "location": "Dallas, TX",
            "currency": "USD",
        },
    )
    assert biz2.status_code == 201
    biz2_id = biz2.json()["id"]
    dash2 = client.get("/dashboard/summary", params={"business_id": biz2_id}, headers=headers)
    assert dash2.status_code == 200
    assert dash2.json()["kpis"]["total_orders"] == 0
