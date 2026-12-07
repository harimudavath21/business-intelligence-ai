"""ML prediction entrypoint."""

from __future__ import annotations

import pandas as pd

from ml.models.demand_forecaster import forecast_product_demand
from ml.models.sales_forecaster import generate_sales_forecast
from ml.preprocessing.cleaner import prepare_daily_sales_series


def run_sales_forecast(
    sales_df: pd.DataFrame,
    business_id: int,
    horizon_days: int = 30,
    force_retrain: bool = False,
) -> dict:
    """Run daily/weekly/monthly revenue forecasting for a business."""
    daily_df = prepare_daily_sales_series(sales_df)
    return generate_sales_forecast(
        daily_df,
        business_id=business_id,
        horizon_days=horizon_days,
        force_retrain=force_retrain,
    )


def run_demand_forecast(sales_df: pd.DataFrame, horizon_days: int = 30) -> dict:
    """Run product-wise and category-wise demand forecasting."""
    return forecast_product_demand(sales_df, horizon_days=horizon_days)
