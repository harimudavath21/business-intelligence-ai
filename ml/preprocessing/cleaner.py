"""Time-series preprocessing and aggregation utilities for ML forecasting."""

from __future__ import annotations

import numpy as np
import pandas as pd


def prepare_daily_sales_series(sales_df: pd.DataFrame) -> pd.DataFrame:
    """Aggregate transactional sales into a contiguous daily time series."""
    if sales_df is None or sales_df.empty:
        return pd.DataFrame(
            columns=["date", "revenue", "orders", "units", "profit"]
        )

    df = sales_df.copy()
    df["order_date"] = pd.to_datetime(df["order_date"], errors="coerce")
    df = df.dropna(subset=["order_date"])
    if df.empty:
        return pd.DataFrame(
            columns=["date", "revenue", "orders", "units", "profit"]
        )

    for col in ("total_amount", "quantity", "profit"):
        if col not in df.columns:
            df[col] = 0.0
        df[col] = pd.to_numeric(df[col], errors="coerce").fillna(0.0).clip(lower=0.0 if col != "profit" else None)

    tx_col = "transaction_id" if "transaction_id" in df.columns else "product_id"
    daily = (
        df.groupby(df["order_date"].dt.normalize(), as_index=False)
        .agg(
            revenue=("total_amount", "sum"),
            orders=(tx_col, "nunique"),
            units=("quantity", "sum"),
            profit=("profit", "sum"),
        )
        .rename(columns={"order_date": "date"})
    )
    daily["date"] = pd.to_datetime(daily["date"])
    daily = daily.sort_values("date").reset_index(drop=True)

    # Reindex to continuous daily calendar so lag and rolling features represent exact days
    full_range = pd.date_range(daily["date"].min(), daily["date"].max(), freq="D")
    daily = (
        daily.set_index("date")
        .reindex(full_range, fill_value=0.0)
        .rename_axis("date")
        .reset_index()
    )
    daily["revenue"] = daily["revenue"].astype(float).clip(lower=0.0)
    daily["orders"] = daily["orders"].astype(float).clip(lower=0.0)
    daily["units"] = daily["units"].astype(float).clip(lower=0.0)
    daily["profit"] = daily["profit"].astype(float)
    return daily


def prepare_product_daily_series(sales_df: pd.DataFrame) -> pd.DataFrame:
    """Build contiguous daily demand series per product_id."""
    if sales_df is None or sales_df.empty:
        return pd.DataFrame(
            columns=["date", "product_id", "product_name", "category", "units", "revenue"]
        )

    df = sales_df.copy()
    df["order_date"] = pd.to_datetime(df["order_date"], errors="coerce")
    df = df.dropna(subset=["order_date"])
    if df.empty:
        return pd.DataFrame(
            columns=["date", "product_id", "product_name", "category", "units", "revenue"]
        )

    df["quantity"] = pd.to_numeric(df["quantity"], errors="coerce").fillna(0.0).clip(lower=0.0)
    df["total_amount"] = pd.to_numeric(df["total_amount"], errors="coerce").fillna(0.0).clip(lower=0.0)

    grouped = (
        df.groupby(
            [df["order_date"].dt.normalize(), "product_id", "product_name", "category"],
            as_index=False,
        )
        .agg(units=("quantity", "sum"), revenue=("total_amount", "sum"))
        .rename(columns={"order_date": "date"})
    )
    grouped["date"] = pd.to_datetime(grouped["date"])
    return grouped.sort_values(["product_id", "date"]).reset_index(drop=True)
