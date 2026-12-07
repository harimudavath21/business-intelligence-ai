"""Time-series evaluation metrics and chronological splitting utilities."""

from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.metrics import mean_absolute_error, r2_score, root_mean_squared_error


def compute_regression_metrics(y_true, y_pred) -> dict[str, float]:
    """Calculate MAE, RMSE, WAPE (%), and R^2 on aligned actual vs predicted arrays."""
    y_t = np.asarray(y_true, dtype=float)
    y_p = np.asarray(y_pred, dtype=float)

    if len(y_t) == 0:
        return {"mae": 0.0, "rmse": 0.0, "wape": 0.0, "r2": 0.0}

    mae = float(mean_absolute_error(y_t, y_p))
    rmse = float(root_mean_squared_error(y_t, y_p))
    denom = float(np.sum(np.abs(y_t)))
    wape = float((np.sum(np.abs(y_t - y_p)) / denom) * 100.0) if denom > 1e-9 else 0.0
    r2 = float(r2_score(y_t, y_p)) if len(y_t) >= 2 and np.var(y_t) > 1e-9 else 0.0

    return {
        "mae": round(mae, 2),
        "rmse": round(rmse, 2),
        "wape": round(wape, 2),
        "r2": round(r2, 4),
    }


def chronological_split(
    df: pd.DataFrame,
    train_ratio: float = 0.70,
    val_ratio: float = 0.15,
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Split a sorted time-series DataFrame chronologically into train, val, and test."""
    n = len(df)
    if n < 15:
        raise ValueError("At least 15 feature rows are required for chronological splitting.")

    train_end = max(10, int(n * train_ratio))
    val_end = max(train_end + 3, int(n * (train_ratio + val_ratio)))
    if val_end >= n:
        val_end = max(train_end + 1, n - 2)

    train_df = df.iloc[:train_end].copy()
    val_df = df.iloc[train_end:val_end].copy()
    test_df = df.iloc[val_end:].copy()

    if test_df.empty:
        test_df = val_df.copy()

    return train_df, val_df, test_df
