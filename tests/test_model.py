import pandas as pd

from ml.product_forecast import forecast_product_demand
from ml.event_intelligence import apply_event_forecast


def test_product_forecast_returns_requested_horizon():
    sales = pd.DataFrame({
        "date": ["2026-01-01", "2026-01-01", "2026-01-02"],
        "product_id": ["P1", "P2", "P1"],
        "product_name": ["Product 1", "Product 2", "Product 1"],
        "category": ["General", "General", "General"],
        "quantity": [2, 1, 4],
        "revenue": [200, 100, 400],
    })

    forecast = forecast_product_demand(sales, days=7)

    assert len(forecast) == 14
    assert set(forecast["product_id"]) == {"P1", "P2"}
    assert (forecast["predicted_quantity"] >= 0).all()


def test_event_forecast_applies_owner_event_multiplier():
    forecast = pd.DataFrame({
        "date": pd.to_datetime(["2026-12-25"]),
        "predicted_revenue": [100.0],
    })
    adjusted = apply_event_forecast(
        forecast,
        country="India",
        events=[{
            "start_date": "2026-12-25",
            "end_date": "2026-12-25",
            "expected_impact": 20,
        }],
    )

    assert adjusted.loc[0, "predicted_revenue"] > 100
