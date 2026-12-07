"""ML training entrypoint."""

from __future__ import annotations

import pandas as pd

from ml.models.sales_forecaster import train_and_evaluate_sales_models
from ml.preprocessing.cleaner import prepare_daily_sales_series


def run_training(sales_df: pd.DataFrame, business_id: int) -> dict:
    """Preprocess historical sales and train/save the best forecasting model."""
    daily_df = prepare_daily_sales_series(sales_df)
    return train_and_evaluate_sales_models(daily_df, business_id=business_id, save_artifact=True)
