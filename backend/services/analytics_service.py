"""Analytics computation service for Dashboard, Sales Analytics, and Product Insights."""

from __future__ import annotations

from datetime import date
from typing import Any

import pandas as pd
from sqlalchemy.orm import Session

from backend.services.data_loader import load_products_df, load_sales_df
from backend.services.inventory_service import compute_inventory_intelligence
from config.currencies import get_currency_symbol
from database.models import Business
from ml.insights import generate_business_insights

WEEKDAY_ORDER = [
    "Monday",
    "Tuesday",
    "Wednesday",
    "Thursday",
    "Friday",
    "Saturday",
    "Sunday",
]


def _currency_symbol(currency: str) -> str:
    return get_currency_symbol(currency)


def _build_period_comparison(sales_df: pd.DataFrame) -> dict[str, Any]:
    if sales_df.empty:
        return {
            "has_comparison": False,
            "current_period_revenue": 0.0,
            "previous_period_revenue": 0.0,
            "revenue_growth_pct": 0.0,
            "current_period_orders": 0,
            "previous_period_orders": 0,
            "orders_growth_pct": 0.0,
            "current_period_profit": 0.0,
            "previous_period_profit": 0.0,
            "profit_growth_pct": 0.0,
            "window_days": 0,
        }

    df = sales_df.copy()
    df["order_date"] = pd.to_datetime(df["order_date"])
    max_d = df["order_date"].max()
    min_d = df["order_date"].min()
    span = (max_d - min_d).days + 1
    if span < 14:
        return {
            "has_comparison": False,
            "current_period_revenue": round(float(df["total_amount"].sum()), 2),
            "previous_period_revenue": 0.0,
            "revenue_growth_pct": 0.0,
            "current_period_orders": int(df["transaction_id"].nunique()),
            "previous_period_orders": 0,
            "orders_growth_pct": 0.0,
            "current_period_profit": round(float(df["profit"].sum()), 2),
            "previous_period_profit": 0.0,
            "profit_growth_pct": 0.0,
            "window_days": span,
        }

    window = 30 if span >= 60 else max(7, span // 2)
    cur_start = max_d - pd.Timedelta(days=window - 1)
    prev_start = cur_start - pd.Timedelta(days=window)

    cur_df = df[df["order_date"] >= cur_start]
    prev_df = df[(df["order_date"] >= prev_start) & (df["order_date"] < cur_start)]

    cur_rev = float(cur_df["total_amount"].sum())
    prev_rev = float(prev_df["total_amount"].sum())
    cur_ord = int(cur_df["transaction_id"].nunique())
    prev_ord = int(prev_df["transaction_id"].nunique())
    cur_prof = float(cur_df["profit"].sum())
    prev_prof = float(prev_df["profit"].sum())

    def pct(c: float, p: float) -> float:
        return round(((c - p) / p) * 100.0, 2) if abs(p) > 1e-6 else 0.0

    return {
        "has_comparison": prev_rev > 0,
        "window_days": window,
        "current_period_revenue": round(cur_rev, 2),
        "previous_period_revenue": round(prev_rev, 2),
        "revenue_growth_pct": pct(cur_rev, prev_rev),
        "current_period_orders": cur_ord,
        "previous_period_orders": prev_ord,
        "orders_growth_pct": pct(cur_ord, prev_ord),
        "current_period_profit": round(cur_prof, 2),
        "previous_period_profit": round(prev_prof, 2),
        "profit_growth_pct": pct(cur_prof, prev_prof),
    }


def compute_dashboard_summary(
    db: Session,
    business: Business,
    start_date: date | None = None,
    end_date: date | None = None,
    category: str | None = None,
) -> dict[str, Any]:
    """Compute executive KPIs, recent transactions, inventory alerts, and AI insights."""
    sales_df = load_sales_df(
        db, business.id, start_date=start_date, end_date=end_date, category=category
    )
    products_df = load_products_df(db, business.id)
    inv_intel = compute_inventory_intelligence(db, business)

    total_revenue = round(float(sales_df["total_amount"].sum()), 2) if not sales_df.empty else 0.0
    total_orders = int(sales_df["transaction_id"].nunique()) if not sales_df.empty else 0
    total_units = round(float(sales_df["quantity"].sum()), 1) if not sales_df.empty else 0.0
    total_profit = round(float(sales_df["profit"].sum()), 2) if not sales_df.empty else 0.0
    avg_order_value = round(total_revenue / total_orders, 2) if total_orders > 0 else 0.0
    profit_margin_pct = round((total_profit / total_revenue) * 100.0, 2) if total_revenue > 0 else 0.0

    if not products_df.empty:
        total_products = int(len(products_df))
        inventory_value = round(
            float((products_df["current_stock"] * products_df["purchase_price"]).sum()), 2
        )
    else:
        total_products = int(sales_df["product_id"].nunique()) if not sales_df.empty else 0
        inventory_value = inv_intel["summary"]["total_inventory_value"]

    recent_tx: list[dict[str, Any]] = []
    if not sales_df.empty:
        recent_df = sales_df.sort_values(["order_date", "id"], ascending=[False, False]).head(15).copy()
        recent_df["order_date"] = recent_df["order_date"].astype(str)
        recent_tx = recent_df.to_dict(orient="records")

    comparison = _build_period_comparison(sales_df)
    alerts_items = inv_intel["alerts"]
    insights = generate_business_insights(
        sales_df=sales_df,
        products_df=products_df,
        inventory_alerts=alerts_items,
        currency_symbol=_currency_symbol(business.currency),
    )

    has_sample_data = bool(
        (not sales_df.empty and sales_df["is_sample"].any())
        or (not products_df.empty and products_df["is_sample"].any())
    )

    categories = sorted(
        list(
            set(
                (sales_df["category"].dropna().tolist() if not sales_df.empty else [])
                + (products_df["category"].dropna().tolist() if not products_df.empty else [])
            )
        )
    )

    return {
        "business": {
            "id": business.id,
            "business_name": business.business_name,
            "category": business.category,
            "location": business.location,
            "currency": business.currency,
            "currency_symbol": _currency_symbol(business.currency),
        },
        "has_sample_data": has_sample_data,
        "categories": categories,
        "kpis": {
            "total_revenue": total_revenue,
            "total_orders": total_orders,
            "total_products": total_products,
            "total_units_sold": total_units,
            "total_profit": total_profit,
            "profit_margin_pct": profit_margin_pct,
            "average_order_value": avg_order_value,
            "current_inventory_value": inventory_value,
        },
        "performance_comparison": comparison,
        "recent_transactions": recent_tx,
        "inventory_alerts": alerts_items[:10],
        "inventory_summary": inv_intel["summary"],
        "ai_insights": insights,
    }


def compute_revenue_breakdown(
    db: Session,
    business: Business,
    start_date: date | None = None,
    end_date: date | None = None,
    category: str | None = None,
) -> dict[str, Any]:
    """Compute core dashboard chart datasets."""
    sales_df = load_sales_df(
        db, business.id, start_date=start_date, end_date=end_date, category=category
    )
    if sales_df.empty:
        return {
            "daily_trend": [],
            "monthly_trend": [],
            "by_product": [],
            "by_category": [],
            "by_weekday": [],
            "top_products": [],
            "low_performing_products": [],
        }

    df = sales_df.copy()
    df["order_dt"] = pd.to_datetime(df["order_date"])

    daily = (
        df.groupby(df["order_dt"].dt.strftime("%Y-%m-%d"), as_index=False)
        .agg(
            revenue=("total_amount", "sum"),
            profit=("profit", "sum"),
            orders=("transaction_id", "nunique"),
            units=("quantity", "sum"),
        )
        .rename(columns={"order_dt": "date"})
        .sort_values("date")
        .round(2)
    )

    monthly = (
        df.groupby(df["order_dt"].dt.strftime("%Y-%m"), as_index=False)
        .agg(
            revenue=("total_amount", "sum"),
            profit=("profit", "sum"),
            orders=("transaction_id", "nunique"),
            units=("quantity", "sum"),
        )
        .rename(columns={"order_dt": "month"})
        .sort_values("month")
        .round(2)
    )

    by_product = (
        df.groupby(["product_id", "product_name", "category"], as_index=False)
        .agg(
            revenue=("total_amount", "sum"),
            profit=("profit", "sum"),
            units_sold=("quantity", "sum"),
            orders=("transaction_id", "nunique"),
        )
        .sort_values("revenue", ascending=False)
        .round(2)
    )

    by_category = (
        df.groupby("category", as_index=False)
        .agg(
            revenue=("total_amount", "sum"),
            profit=("profit", "sum"),
            units_sold=("quantity", "sum"),
            orders=("transaction_id", "nunique"),
        )
        .sort_values("revenue", ascending=False)
        .round(2)
    )

    daily_for_wd = daily.copy()
    daily_for_wd["weekday"] = pd.to_datetime(daily_for_wd["date"]).dt.strftime("%A")
    by_weekday = (
        daily_for_wd.groupby("weekday", as_index=False)
        .agg(
            avg_daily_revenue=("revenue", "mean"),
            total_revenue=("revenue", "sum"),
            avg_orders=("orders", "mean"),
        )
        .round(2)
    )
    by_weekday["weekday"] = pd.Categorical(
        by_weekday["weekday"], categories=WEEKDAY_ORDER, ordered=True
    )
    by_weekday = by_weekday.sort_values("weekday")
    by_weekday["weekday"] = by_weekday["weekday"].astype(str)

    top_products = by_product.sort_values("units_sold", ascending=False).head(8)
    low_products = by_product.sort_values("units_sold", ascending=True).head(8)

    return {
        "daily_trend": daily.to_dict(orient="records"),
        "monthly_trend": monthly.to_dict(orient="records"),
        "by_product": by_product.to_dict(orient="records"),
        "by_category": by_category.to_dict(orient="records"),
        "by_weekday": by_weekday.to_dict(orient="records"),
        "top_products": top_products.to_dict(orient="records"),
        "low_performing_products": low_products.to_dict(orient="records"),
    }


def compute_sales_analytics(
    db: Session,
    business: Business,
    start_date: date | None = None,
    end_date: date | None = None,
    category: str | None = None,
) -> dict[str, Any]:
    """Compute granular daily, weekly, monthly, yearly, growth, AOV, and profit analytics."""
    sales_df = load_sales_df(
        db, business.id, start_date=start_date, end_date=end_date, category=category
    )
    if sales_df.empty:
        return {
            "summary": {
                "total_revenue": 0.0,
                "total_profit": 0.0,
                "total_orders": 0,
                "total_units": 0.0,
                "aov": 0.0,
                "profit_margin_pct": 0.0,
                "latest_monthly_growth_pct": 0.0,
            },
            "daily": [],
            "weekly": [],
            "monthly": [],
            "yearly": [],
            "by_category": [],
            "by_product": [],
            "by_weekday": [],
            "by_payment_method": [],
        }

    df = sales_df.copy()
    df["order_dt"] = pd.to_datetime(df["order_date"])

    def _agg_period(frame: pd.DataFrame, period_col: str) -> pd.DataFrame:
        g = (
            frame.groupby(period_col, as_index=False)
            .agg(
                revenue=("total_amount", "sum"),
                profit=("profit", "sum"),
                orders=("transaction_id", "nunique"),
                units=("quantity", "sum"),
                discount=("discount", "sum"),
            )
            .sort_values(period_col)
        )
        g["aov"] = (g["revenue"] / g["orders"].replace(0, pd.NA)).fillna(0.0)
        g["profit_margin_pct"] = (
            (g["profit"] / g["revenue"].replace(0, pd.NA)) * 100.0
        ).fillna(0.0)
        g["revenue_growth_pct"] = (g["revenue"].pct_change() * 100.0).fillna(0.0)
        return g.round(2)

    df["day"] = df["order_dt"].dt.strftime("%Y-%m-%d")
    df["week"] = df["order_dt"].dt.to_period("W").apply(lambda p: p.start_time.strftime("%Y-%m-%d"))
    df["month"] = df["order_dt"].dt.strftime("%Y-%m")
    df["year"] = df["order_dt"].dt.strftime("%Y")

    daily = _agg_period(df, "day").rename(columns={"day": "period"})
    weekly = _agg_period(df, "week").rename(columns={"week": "period"})
    monthly = _agg_period(df, "month").rename(columns={"month": "period"})
    yearly = _agg_period(df, "year").rename(columns={"year": "period"})

    by_category = (
        df.groupby("category", as_index=False)
        .agg(
            revenue=("total_amount", "sum"),
            profit=("profit", "sum"),
            orders=("transaction_id", "nunique"),
            units=("quantity", "sum"),
        )
        .sort_values("revenue", ascending=False)
    )
    by_category["profit_margin_pct"] = (
        (by_category["profit"] / by_category["revenue"].replace(0, pd.NA)) * 100.0
    ).fillna(0.0)
    by_category = by_category.round(2)

    by_product = (
        df.groupby(["product_id", "product_name", "category"], as_index=False)
        .agg(
            revenue=("total_amount", "sum"),
            profit=("profit", "sum"),
            orders=("transaction_id", "nunique"),
            units=("quantity", "sum"),
            avg_unit_price=("unit_price", "mean"),
        )
        .sort_values("revenue", ascending=False)
    )
    by_product["profit_margin_pct"] = (
        (by_product["profit"] / by_product["revenue"].replace(0, pd.NA)) * 100.0
    ).fillna(0.0)
    by_product = by_product.round(2)

    daily_wd = daily.copy()
    daily_wd["weekday"] = pd.to_datetime(daily_wd["period"]).dt.strftime("%A")
    by_weekday = (
        daily_wd.groupby("weekday", as_index=False)
        .agg(
            avg_revenue=("revenue", "mean"),
            total_revenue=("revenue", "sum"),
            avg_orders=("orders", "mean"),
            avg_profit=("profit", "mean"),
        )
        .round(2)
    )
    by_weekday["weekday"] = pd.Categorical(
        by_weekday["weekday"], categories=WEEKDAY_ORDER, ordered=True
    )
    by_weekday = by_weekday.sort_values("weekday")
    by_weekday["weekday"] = by_weekday["weekday"].astype(str)

    by_payment = (
        df.groupby("payment_method", as_index=False)
        .agg(
            revenue=("total_amount", "sum"),
            orders=("transaction_id", "nunique"),
        )
        .sort_values("revenue", ascending=False)
        .round(2)
    )

    total_rev = float(df["total_amount"].sum())
    total_prof = float(df["profit"].sum())
    total_ord = int(df["transaction_id"].nunique())
    latest_growth = (
        float(monthly["revenue_growth_pct"].iloc[-1]) if len(monthly) >= 2 else 0.0
    )

    return {
        "summary": {
            "total_revenue": round(total_rev, 2),
            "total_profit": round(total_prof, 2),
            "total_orders": total_ord,
            "total_units": round(float(df["quantity"].sum()), 1),
            "aov": round(total_rev / total_ord, 2) if total_ord else 0.0,
            "profit_margin_pct": round((total_prof / total_rev) * 100.0, 2)
            if total_rev
            else 0.0,
            "latest_monthly_growth_pct": round(latest_growth, 2),
        },
        "daily": daily.to_dict(orient="records"),
        "weekly": weekly.to_dict(orient="records"),
        "monthly": monthly.to_dict(orient="records"),
        "yearly": yearly.to_dict(orient="records"),
        "by_category": by_category.to_dict(orient="records"),
        "by_product": by_product.to_dict(orient="records"),
        "by_weekday": by_weekday.to_dict(orient="records"),
        "by_payment_method": by_payment.to_dict(orient="records"),
    }


def compute_product_insights(
    db: Session,
    business: Business,
    start_date: date | None = None,
    end_date: date | None = None,
) -> dict[str, Any]:
    """Compute product rankings, profitability, trends, and category insights."""
    sales_df = load_sales_df(db, business.id, start_date=start_date, end_date=end_date)
    if sales_df.empty:
        return {
            "products": [],
            "best_selling": [],
            "worst_selling": [],
            "highest_revenue": [],
            "highest_profit": [],
            "category_summary": [],
            "monthly_product_trends": [],
        }

    df = sales_df.copy()
    df["order_dt"] = pd.to_datetime(df["order_date"])
    max_d = df["order_dt"].max()
    min_d = df["order_dt"].min()
    span = max(1, (max_d - min_d).days + 1)

    agg = (
        df.groupby(["product_id", "product_name", "category"], as_index=False)
        .agg(
            units_sold=("quantity", "sum"),
            revenue=("total_amount", "sum"),
            profit=("profit", "sum"),
            orders=("transaction_id", "nunique"),
            avg_price=("unit_price", "mean"),
            avg_cost=("cost_price", "mean"),
        )
    )
    agg["profit_margin_pct"] = (
        (agg["profit"] / agg["revenue"].replace(0, pd.NA)) * 100.0
    ).fillna(0.0)
    agg["daily_velocity"] = agg["units_sold"] / span

    # Momentum: last 30 days vs previous 30 days
    if span >= 30:
        cutoff = max_d - pd.Timedelta(days=15 if span < 60 else 30)
        prev_cut = cutoff - pd.Timedelta(days=15 if span < 60 else 30)
        rec = df[df["order_dt"] > cutoff].groupby("product_id")["quantity"].sum()
        prv = df[(df["order_dt"] > prev_cut) & (df["order_dt"] <= cutoff)].groupby("product_id")["quantity"].sum()
        agg["recent_units"] = agg["product_id"].map(rec).fillna(0.0)
        agg["prior_units"] = agg["product_id"].map(prv).fillna(0.0)
        agg["growth_pct"] = agg.apply(
            lambda r: ((r["recent_units"] - r["prior_units"]) / r["prior_units"] * 100.0)
            if r["prior_units"] > 0
            else 0.0,
            axis=1,
        )
    else:
        agg["recent_units"] = agg["units_sold"]
        agg["prior_units"] = 0.0
        agg["growth_pct"] = 0.0

    agg = agg.round(2)

    cat_summary = (
        agg.groupby("category", as_index=False)
        .agg(
            product_count=("product_id", "count"),
            units_sold=("units_sold", "sum"),
            revenue=("revenue", "sum"),
            profit=("profit", "sum"),
        )
        .sort_values("revenue", ascending=False)
    )
    cat_summary["profit_margin_pct"] = (
        (cat_summary["profit"] / cat_summary["revenue"].replace(0, pd.NA)) * 100.0
    ).fillna(0.0)
    cat_summary = cat_summary.round(2)

    df["month"] = df["order_dt"].dt.strftime("%Y-%m")
    top_names = agg.sort_values("revenue", ascending=False).head(8)["product_name"].tolist()
    trends = (
        df[df["product_name"].isin(top_names)]
        .groupby(["month", "product_name"], as_index=False)
        .agg(revenue=("total_amount", "sum"), units_sold=("quantity", "sum"))
        .sort_values(["month", "revenue"], ascending=[True, False])
        .round(2)
    )

    return {
        "products": agg.sort_values("revenue", ascending=False).to_dict(orient="records"),
        "best_selling": agg.sort_values("units_sold", ascending=False).head(8).to_dict(orient="records"),
        "worst_selling": agg.sort_values("units_sold", ascending=True).head(8).to_dict(orient="records"),
        "highest_revenue": agg.sort_values("revenue", ascending=False).head(8).to_dict(orient="records"),
        "highest_profit": agg.sort_values("profit", ascending=False).head(8).to_dict(orient="records"),
        "category_summary": cat_summary.to_dict(orient="records"),
        "monthly_product_trends": trends.to_dict(orient="records"),
    }
