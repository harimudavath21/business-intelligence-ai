"""Tests for ML preprocessing, causal features, chronological evaluation, and forecasting."""

from __future__ import annotations

import pandas as pd

from ml.evaluation.metrics import chronological_split
from ml.feature_engineering.features import FEATURE_COLUMNS, create_time_series_features
from ml.models.demand_forecaster import forecast_product_demand
from ml.models.sales_forecaster import (
    generate_sales_forecast,
    load_saved_sales_bundle,
    train_and_evaluate_sales_models,
)
from ml.preprocessing.cleaner import prepare_daily_sales_series


def test_chronological_split_and_no_leakage():
    sample_sales = pd.read_csv("data/sample/retail_sales_sample.csv")
    daily = prepare_daily_sales_series(sample_sales)
    featured = create_time_series_features(daily).dropna(subset=FEATURE_COLUMNS)

    # Verify lag_1 equals previous day's revenue (no current-day leakage)
    idx = featured.index[5]
    assert featured.loc[idx, "lag_1"] == featured.loc[idx - 1, "revenue"]

    train_df, val_df, test_df = chronological_split(featured)
    assert train_df["date"].max() < val_df["date"].min()
    assert val_df["date"].max() < test_df["date"].min()


def test_multi_model_training_persistence_and_forecasting(test_db_session):
    sample_sales = pd.read_csv("data/sample/retail_sales_sample.csv")
    daily = prepare_daily_sales_series(sample_sales)

    bundle = train_and_evaluate_sales_models(daily, business_id=99, save_artifact=True)
    assert len(bundle["comparison"]) == 4
    model_names = {m["model_name"] for m in bundle["comparison"]}
    assert model_names == {
        "Linear Regression",
        "Random Forest",
        "Gradient Boosting",
        "XGBoost",
    }

    loaded = load_saved_sales_bundle(99)
    assert loaded is not None
    assert loaded["best_model_name"] == bundle["best_model_name"]

    fc_7 = generate_sales_forecast(daily, business_id=99, horizon_days=7)
    assert fc_7["sufficient_data"] is True
    assert len(fc_7["forecasts"]) == 7

    fc_30 = generate_sales_forecast(daily, business_id=99, horizon_days=30)
    assert fc_30["sufficient_data"] is True
    assert len(fc_30["forecasts"]) == 30
    assert len(fc_30["high_sales_days"]) > 0
    assert len(fc_30["low_sales_days"]) > 0

    demand = forecast_product_demand(sample_sales, horizon_days=30)
    assert demand["sufficient_data"] is True
    assert len(demand["products"]) == 16
    assert len(demand["categories"]) == 6


def test_insufficient_data_returns_graceful_message(test_db_session):
    tiny_daily = pd.DataFrame(
        {
            "date": pd.date_range("2026-11-01", periods=10, freq="D"),
            "revenue": [100.0 + i * 5 for i in range(10)],
        }
    )
    fc = generate_sales_forecast(tiny_daily, business_id=101, horizon_days=7)
    assert fc["sufficient_data"] is False
    assert "Insufficient" in fc["message"]
    assert fc["forecasts"] == []
