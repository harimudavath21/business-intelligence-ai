"""KPI formatting and native metric card row helpers."""

from __future__ import annotations

from typing import Any

import streamlit as st

from app.config import CURRENCY_SYMBOLS


def currency_symbol(currency: str | None) -> str:
    return CURRENCY_SYMBOLS.get((currency or "USD").upper(), "$")


def fmt_currency(value: float, symbol: str = "$") -> str:
    return f"{symbol}{value:,.2f}"


def fmt_int(value: float | int) -> str:
    return f"{int(round(value)):,}"


def render_kpi_cards(
    kpis: dict[str, Any],
    symbol: str = "$",
    comparison: dict[str, Any] | None = None,
    daily_trend: list[dict[str, Any]] | None = None,
) -> None:
    """Render responsive executive KPI cards using native Streamlit metrics."""
    rev_spark = [d["revenue"] for d in (daily_trend or [])[-14:]] or None
    ord_spark = [d["orders"] for d in (daily_trend or [])[-14:]] or None
    prof_spark = [d["profit"] for d in (daily_trend or [])[-14:]] or None

    rev_delta = None
    ord_delta = None
    prof_delta = None
    if comparison and comparison.get("has_comparison"):
        w = comparison.get("window_days", 30)
        rev_delta = f"{comparison.get('revenue_growth_pct', 0):+.1f}% ({w}d)"
        ord_delta = f"{comparison.get('orders_growth_pct', 0):+.1f}% ({w}d)"
        prof_delta = f"{comparison.get('profit_growth_pct', 0):+.1f}% ({w}d)"

    with st.container(horizontal=True):
        st.metric(
            "Total revenue",
            fmt_currency(kpis.get("total_revenue", 0.0), symbol),
            delta=rev_delta,
            border=True,
            chart_data=rev_spark,
            chart_type="line" if rev_spark else "line",
        )
        st.metric(
            "Total orders",
            fmt_int(kpis.get("total_orders", 0)),
            delta=ord_delta,
            border=True,
            chart_data=ord_spark,
            chart_type="bar",
        )
        st.metric(
            "Total profit",
            fmt_currency(kpis.get("total_profit", 0.0), symbol),
            delta=prof_delta or f"{kpis.get('profit_margin_pct', 0.0):.1f}% margin",
            border=True,
            chart_data=prof_spark,
            chart_type="line",
        )
        st.metric(
            "Average order value",
            fmt_currency(kpis.get("average_order_value", 0.0), symbol),
            border=True,
        )

    with st.container(horizontal=True):
        st.metric(
            "Total products",
            fmt_int(kpis.get("total_products", 0)),
            border=True,
        )
        st.metric(
            "Total units sold",
            fmt_int(kpis.get("total_units_sold", 0)),
            border=True,
        )
        st.metric(
            "Current inventory value",
            fmt_currency(kpis.get("current_inventory_value", 0.0), symbol),
            border=True,
        )
        st.metric(
            "Gross margin",
            f"{kpis.get('profit_margin_pct', 0.0):.1f}%",
            border=True,
        )
