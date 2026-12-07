"""Product-wise and category-wise demand forecasting module."""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd
from sklearn.ensemble import GradientBoostingRegressor

from ml.feature_engineering.features import FEATURE_COLUMNS, create_time_series_features
from ml.preprocessing.cleaner import prepare_product_daily_series


def forecast_product_demand(
    sales_df: pd.DataFrame,
    horizon_days: int = 30,
) -> dict[str, Any]:
    """Predict 7-day and 30-day unit demand for each product and category."""
    if sales_df is None or sales_df.empty:
        return {
            "sufficient_data": False,
            "message": "No sales records available for product demand forecasting.",
            "products": [],
            "categories": [],
            "high_demand_products": [],
            "low_demand_products": [],
        }

    prod_daily = prepare_product_daily_series(sales_df)
    if prod_daily.empty:
        return {
            "sufficient_data": False,
            "message": "No valid product demand observations available.",
            "products": [],
            "categories": [],
            "high_demand_products": [],
            "low_demand_products": [],
        }

    global_min = prod_daily["date"].min()
    global_max = prod_daily["date"].max()
    total_span_days = max(1, (global_max - global_min).days + 1)

    if total_span_days < 7:
        return {
            "sufficient_data": False,
            "message": (
                f"Only {total_span_days} days of sales history exist. "
                "At least 7 days are required to project product demand."
            ),
            "products": [],
            "categories": [],
            "high_demand_products": [],
            "low_demand_products": [],
        }

    full_calendar = pd.date_range(global_min, global_max, freq="D")
    product_results: list[dict[str, Any]] = []

    for (pid, pname, category), grp in prod_daily.groupby(
        ["product_id", "product_name", "category"]
    ):
        series = (
            grp.set_index("date")["units"]
            .reindex(full_calendar, fill_value=0.0)
            .rename_axis("date")
            .reset_index()
            .rename(columns={"units": "revenue"})  # reuse causal feature builder
        )

        recent_14 = float(series["revenue"].tail(14).mean())
        prior_14 = (
            float(series["revenue"].iloc[-28:-14].mean())
            if len(series) >= 28
            else float(series["revenue"].head(max(1, len(series) - 14)).mean() or recent_14)
        )
        growth_pct = (
            ((recent_14 - prior_14) / prior_14) * 100.0
            if prior_14 > 0.05
            else (0.0 if recent_14 == 0 else 100.0)
        )

        # Use GradientBoosting for products with >= 60 days history, else trend-adjusted moving avg
        if len(series) >= 60 and series["revenue"].sum() > 0:
            featured = create_time_series_features(series, target_col="revenue")
            train_df = featured.dropna(subset=FEATURE_COLUMNS + ["revenue"])
            if len(train_df) >= 25:
                model = GradientBoostingRegressor(
                    n_estimators=90, max_depth=3, learning_rate=0.05, random_state=42
                )
                model.fit(train_df[FEATURE_COLUMNS], train_df["revenue"])

                working = series.copy()
                daily_preds: list[float] = []
                for _ in range(horizon_days):
                    next_d = working["date"].max() + pd.Timedelta(days=1)
                    comb = pd.concat(
                        [working, pd.DataFrame({"date": [next_d], "revenue": [0.0]})],
                        ignore_index=True,
                    )
                    feats = create_time_series_features(comb, target_col="revenue")
                    X_next = feats[FEATURE_COLUMNS].iloc[[-1]].ffill().fillna(0.0)
                    p = max(0.0, float(model.predict(X_next)[0]))
                    daily_preds.append(p)
                    working = pd.concat(
                        [working, pd.DataFrame({"date": [next_d], "revenue": [p]})],
                        ignore_index=True,
                    )
                method = "GradientBoosting"
            else:
                daily_preds = [max(0.0, recent_14)] * horizon_days
                method = "14d Moving Average"
        else:
            # Trend-adjusted weekday baseline for shorter histories
            slope_adj = 1.0 + np.clip(growth_pct / 400.0, -0.25, 0.25)
            daily_preds = [max(0.0, recent_14 * slope_adj)] * horizon_days
            method = "Trend-Adjusted Baseline"

        pred_7d = round(float(sum(daily_preds[:7])), 1)
        pred_30d = round(float(sum(daily_preds[:30])), 1)
        avg_daily_pred = round(float(np.mean(daily_preds)), 2)

        if growth_pct >= 10:
            trend_label = "Rising"
        elif growth_pct <= -10:
            trend_label = "Declining"
        else:
            trend_label = "Stable"

        product_results.append(
            {
                "product_id": pid,
                "product_name": pname,
                "category": category,
                "historical_total_units": round(float(series["revenue"].sum()), 1),
                "recent_daily_avg": round(recent_14, 2),
                "predicted_daily_avg": avg_daily_pred,
                "predicted_7d_units": pred_7d,
                "predicted_30d_units": pred_30d,
                "demand_growth_pct": round(growth_pct, 1),
                "trend": trend_label,
                "method": method,
            }
        )

    res_df = pd.DataFrame(product_results).sort_values(
        "predicted_30d_units", ascending=False
    )

    cat_df = (
        res_df.groupby("category", as_index=False)
        .agg(
            product_count=("product_id", "count"),
            predicted_7d_units=("predicted_7d_units", "sum"),
            predicted_30d_units=("predicted_30d_units", "sum"),
            historical_total_units=("historical_total_units", "sum"),
        )
        .sort_values("predicted_30d_units", ascending=False)
        .round(1)
    )

    high_demand = res_df.head(5).to_dict(orient="records")
    low_demand = res_df.tail(5).sort_values("predicted_30d_units", ascending=True).to_dict(
        orient="records"
    )

    return {
        "sufficient_data": True,
        "message": "Product demand forecasts generated.",
        "products": res_df.to_dict(orient="records"),
        "categories": cat_df.to_dict(orient="records"),
        "high_demand_products": high_demand,
        "low_demand_products": low_demand,
    }
