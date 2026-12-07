"""Causal feature engineering for retail sales and demand forecasting."""

from __future__ import annotations

import numpy as np
import pandas as pd

FEATURE_COLUMNS: list[str] = [
    "day_of_month",
    "day_of_week",
    "is_weekend",
    "month",
    "quarter",
    "day_of_year",
    "week_of_year",
    "is_month_start",
    "is_month_end",
    "is_payday_window",
    "is_holiday_season",
    "sin_doy",
    "cos_doy",
    "sin_dow",
    "cos_dow",
    "trend_index",
    "lag_1",
    "lag_2",
    "lag_3",
    "lag_7",
    "lag_14",
    "lag_28",
    "rolling_mean_7",
    "rolling_std_7",
    "rolling_mean_14",
    "rolling_mean_30",
    "rolling_max_7",
    "ewm_7",
]


def create_time_series_features(
    daily_df: pd.DataFrame, target_col: str = "revenue"
) -> pd.DataFrame:
    """Create strictly causal calendar, lag, rolling, and seasonal features.

    All lag and rolling features use shifted historical values so target_col at time t
    never leaks into the feature vector for time t.
    """
    df = daily_df.copy()
    df["date"] = pd.to_datetime(df["date"])
    df = df.sort_values("date").reset_index(drop=True)

    # Calendar & seasonality features
    df["day_of_month"] = df["date"].dt.day
    df["day_of_week"] = df["date"].dt.dayofweek
    df["is_weekend"] = (df["day_of_week"] >= 5).astype(int)
    df["month"] = df["date"].dt.month
    df["quarter"] = df["date"].dt.quarter
    df["day_of_year"] = df["date"].dt.dayofyear
    df["week_of_year"] = df["date"].dt.isocalendar().week.astype(int)
    df["is_month_start"] = df["date"].dt.is_month_start.astype(int)
    df["is_month_end"] = df["date"].dt.is_month_end.astype(int)
    df["is_payday_window"] = (
        (df["day_of_month"] <= 5) | (df["day_of_month"] >= 26)
    ).astype(int)
    df["is_holiday_season"] = df["month"].isin([11, 12]).astype(int)

    df["sin_doy"] = np.sin(2 * np.pi * df["day_of_year"] / 365.25)
    df["cos_doy"] = np.cos(2 * np.pi * df["day_of_year"] / 365.25)
    df["sin_dow"] = np.sin(2 * np.pi * df["day_of_week"] / 7.0)
    df["cos_dow"] = np.cos(2 * np.pi * df["day_of_week"] / 7.0)
    df["trend_index"] = np.arange(len(df), dtype=float)

    # Causal lag and rolling statistics (shifted by 1 day)
    shifted = df[target_col].shift(1)
    df["lag_1"] = shifted
    df["lag_2"] = df[target_col].shift(2)
    df["lag_3"] = df[target_col].shift(3)
    df["lag_7"] = df[target_col].shift(7)
    df["lag_14"] = df[target_col].shift(14)
    df["lag_28"] = df[target_col].shift(28)

    df["rolling_mean_7"] = shifted.rolling(window=7, min_periods=3).mean()
    df["rolling_std_7"] = shifted.rolling(window=7, min_periods=3).std().fillna(0.0)
    df["rolling_mean_14"] = shifted.rolling(window=14, min_periods=5).mean()
    df["rolling_mean_30"] = shifted.rolling(window=30, min_periods=7).mean()
    df["rolling_max_7"] = shifted.rolling(window=7, min_periods=3).max()
    df["ewm_7"] = shifted.ewm(span=7, min_periods=1).mean()

    return df
