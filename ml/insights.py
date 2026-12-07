"""Data-backed AI Business Insights generator derived purely from real metrics and forecasts."""

from __future__ import annotations

from typing import Any

import pandas as pd


def generate_business_insights(
    sales_df: pd.DataFrame,
    products_df: pd.DataFrame | None = None,
    inventory_alerts: list[dict[str, Any]] | None = None,
    forecast_result: dict[str, Any] | None = None,
    currency_symbol: str = "$",
) -> list[dict[str, str]]:
    """Derive factual, actionable business insights without fabricating statistics."""
    insights: list[dict[str, str]] = []

    if sales_df is None or sales_df.empty:
        return [
            {
                "type": "info",
                "title": "No sales records available yet",
                "insight": "Upload historical CSV/Excel sales files or load the demonstration dataset to unlock AI performance insights.",
                "recommendation": "Navigate to Data Management to import your sales and product catalog.",
            }
        ]

    df = sales_df.copy()
    df["order_date"] = pd.to_datetime(df["order_date"], errors="coerce")
    df = df.dropna(subset=["order_date"]).sort_values("order_date")
    if df.empty:
        return insights

    max_date = df["order_date"].max()
    min_date = df["order_date"].min()
    span_days = (max_date - min_date).days + 1

    # 1. Period-over-period revenue comparison (last 30d vs prior 30d)
    if span_days >= 28:
        window = 30 if span_days >= 60 else max(7, span_days // 2)
        recent_start = max_date - pd.Timedelta(days=window - 1)
        prev_start = recent_start - pd.Timedelta(days=window)

        recent_rev = float(df[df["order_date"] >= recent_start]["total_amount"].sum())
        prev_rev = float(
            df[(df["order_date"] >= prev_start) & (df["order_date"] < recent_start)][
                "total_amount"
            ].sum()
        )
        if prev_rev > 0:
            pct = ((recent_rev - prev_rev) / prev_rev) * 100.0
            direction = "increased" if pct >= 0 else "decreased"
            insights.append(
                {
                    "type": "positive" if pct >= 0 else "warning",
                    "title": f"Revenue {direction} by {abs(pct):.1f}% over the last {window} days",
                    "insight": (
                        f"Revenue over the latest {window}-day window reached {currency_symbol}{recent_rev:,.2f} "
                        f"compared with {currency_symbol}{prev_rev:,.2f} in the prior {window} days."
                    ),
                    "recommendation": (
                        "Scale stock for top-momentum SKUs to sustain growth."
                        if pct >= 0
                        else "Audit slow-moving categories and run targeted promotions on high-margin bundles."
                    ),
                }
            )

    # 2. Top weekday vs weakest weekday
    daily = (
        df.groupby(df["order_date"].dt.normalize(), as_index=False)["total_amount"]
        .sum()
        .rename(columns={"order_date": "date", "total_amount": "revenue"})
    )
    daily["day_name"] = pd.to_datetime(daily["date"]).dt.strftime("%A")
    wd_avg = daily.groupby("day_name")["revenue"].mean().sort_values(ascending=False)
    if len(wd_avg) >= 2:
        best_day = str(wd_avg.index[0])
        best_val = float(wd_avg.iloc[0])
        low_day = str(wd_avg.index[-1])
        low_val = float(wd_avg.iloc[-1])
        lift = ((best_val - low_val) / low_val * 100.0) if low_val > 0 else 0.0
        insights.append(
            {
                "type": "info",
                "title": f"{best_day} is your highest-performing weekday (+{lift:.1f}% vs {low_day})",
                "insight": (
                    f"Average daily revenue on {best_day} is {currency_symbol}{best_val:,.2f}, "
                    f"while {low_day} averages {currency_symbol}{low_val:,.2f}."
                ),
                "recommendation": f"Ensure replenishment arrives before {best_day} and schedule flash offers on {low_day} to lift off-peak traffic.",
            }
        )

    # 3. Dominant category share & profit margin
    cat_agg = (
        df.groupby("category", as_index=False)
        .agg(revenue=("total_amount", "sum"), profit=("profit", "sum"))
        .sort_values("revenue", ascending=False)
    )
    total_rev = float(df["total_amount"].sum())
    if not cat_agg.empty and total_rev > 0:
        top_cat = cat_agg.iloc[0]
        share = (float(top_cat["revenue"]) / total_rev) * 100.0
        insights.append(
            {
                "type": "info",
                "title": f"{top_cat['category']} drives {share:.1f}% of total revenue",
                "insight": (
                    f"{top_cat['category']} generated {currency_symbol}{float(top_cat['revenue']):,.2f} in revenue "
                    f"and {currency_symbol}{float(top_cat['profit']):,.2f} in gross profit."
                ),
                "recommendation": "Protect stock availability on hero SKUs in this category and cross-sell complementary items.",
            }
        )

    # 4. Product demand momentum (rising & declining products)
    if span_days >= 28:
        cutoff = max_date - pd.Timedelta(days=14)
        prev_cutoff = cutoff - pd.Timedelta(days=14)
        rec_p = df[df["order_date"] > cutoff].groupby("product_name")["quantity"].sum()
        prv_p = df[(df["order_date"] > prev_cutoff) & (df["order_date"] <= cutoff)].groupby("product_name")["quantity"].sum()
        joined = pd.DataFrame({"recent": rec_p, "prior": prv_p}).fillna(0.0)
        joined = joined[joined["prior"] >= 5]
        if not joined.empty:
            joined["change_pct"] = ((joined["recent"] - joined["prior"]) / joined["prior"]) * 100.0
            fastest = joined.sort_values("change_pct", ascending=False).iloc[0]
            slowest = joined.sort_values("change_pct", ascending=True).iloc[0]
            if fastest["change_pct"] > 5:
                insights.append(
                    {
                        "type": "positive",
                        "title": f"Rising demand: {fastest.name} (+{fastest['change_pct']:.1f}%)",
                        "insight": f"Units sold increased from {int(fastest['prior'])} to {int(fastest['recent'])} over the last 14 days.",
                        "recommendation": "Increase safety stock and verify supplier lead time so momentum does not cause a stockout.",
                    }
                )
            if slowest["change_pct"] < -10:
                insights.append(
                    {
                        "type": "warning",
                        "title": f"Declining sales: {slowest.name} ({slowest['change_pct']:.1f}%)",
                        "insight": f"Units sold fell from {int(slowest['prior'])} to {int(slowest['recent'])} over the last 14 days.",
                        "recommendation": "Review pricing, shelf placement, or run a bundle discount before capital gets tied up.",
                    }
                )

    # 5. Urgent Inventory Stockout / Reorder alerts
    if inventory_alerts:
        urgent = [
            a for a in inventory_alerts if a.get("status") in ("Out of Stock", "Critical", "Low Stock")
        ]
        if urgent:
            top_names = ", ".join(a["product_name"] for a in urgent[:3])
            insights.append(
                {
                    "type": "critical",
                    "title": f"{len(urgent)} product(s) require inventory replenishment",
                    "insight": f"Priority items at risk: {top_names}.",
                    "recommendation": "Review suggested reorder quantities in Inventory Intelligence immediately.",
                }
            )
        overstocked = [a for a in inventory_alerts if a.get("status") == "Overstocked"]
        if overstocked:
            insights.append(
                {
                    "type": "warning",
                    "title": f"{len(overstocked)} overstocked product(s) tying up working capital",
                    "insight": f"Items such as {overstocked[0]['product_name']} exceed optimal coverage thresholds.",
                    "recommendation": "Pause automatic reorders for overstocked SKUs and run multi-buy promotions.",
                }
            )

    # 6. Forecast peak day ahead
    if forecast_result and forecast_result.get("sufficient_data"):
        high_days = forecast_result.get("high_sales_days") or []
        if high_days:
            peak = high_days[0]
            insights.append(
                {
                    "type": "positive",
                    "title": f"Forecasted peak sales day: {peak['date']} ({peak['day_name']})",
                    "insight": (
                        f"The {forecast_result.get('model_used')} model projects "
                        f"{currency_symbol}{peak['predicted_revenue']:,.2f} on {peak['date']}."
                    ),
                    "recommendation": "Schedule extra fulfillment capacity and pre-position fast-moving inventory ahead of this peak.",
                }
            )

    return insights
