"""Sales Analytics page."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from app.api_client import ApiError, api_request, get_active_business, get_active_business_id
from app.components.charts import bar_chart, donut_chart, line_trend_chart
from app.components.empty_states import render_no_data_empty_state
from app.components.metrics import currency_symbol, fmt_currency

business_id = get_active_business_id()
active_biz = get_active_business() or {}
sym = currency_symbol(active_biz.get("currency"))

if not business_id:
    st.warning("Select a business to view sales analytics.")
    st.stop()

try:
    base = api_request("/dashboard/summary", params={"business_id": business_id})
except ApiError as exc:
    st.error(str(exc))
    st.stop()

if base.get("kpis", {}).get("total_orders", 0) == 0:
    render_no_data_empty_state("sales analytics")
    st.stop()

categories = ["All"] + base.get("categories", [])
with st.container(border=True):
    c1, c2 = st.columns([1.2, 1.8])
    with c1:
        selected_cat = st.selectbox("Category", options=categories, key="sa_cat")
    with c2:
        date_range = st.date_input("Date range filter", value=(), key="sa_dates")

start_d = date_range[0].isoformat() if isinstance(date_range, (tuple, list)) and len(date_range) == 2 else None
end_d = date_range[1].isoformat() if isinstance(date_range, (tuple, list)) and len(date_range) == 2 else None

try:
    with st.spinner("Computing sales analytics..."):
        analytics = api_request(
            "/sales/analytics",
            params={
                "business_id": business_id,
                "start_date": start_d,
                "end_date": end_d,
                "category": None if selected_cat == "All" else selected_cat,
            },
        )
except ApiError as exc:
    st.error(str(exc))
    st.stop()

summary = analytics.get("summary", {})

with st.container(horizontal=True):
    st.metric("Revenue", fmt_currency(summary.get("total_revenue", 0.0), sym), border=True)
    st.metric("Profit", fmt_currency(summary.get("total_profit", 0.0), sym), delta=f"{summary.get('profit_margin_pct', 0.0):.1f}% margin", border=True)
    st.metric("Orders", f"{summary.get('total_orders', 0):,}", border=True)
    st.metric("Average order value", fmt_currency(summary.get("aov", 0.0), sym), border=True)
    st.metric("Latest monthly growth", f"{summary.get('latest_monthly_growth_pct', 0.0):+.1f}%", border=True)

# Time-series granularity switcher
with st.container(border=True):
    st.subheader("Revenue, profit & order volume trends")
    granularity = st.segmented_control(
        "Granularity",
        options=["Daily", "Weekly", "Monthly", "Yearly"],
        default="Monthly",
        key="sa_granularity",
    )
    series_key = (granularity or "Monthly").lower()
    ts_df = pd.DataFrame(analytics.get(series_key, []))
    if not ts_df.empty:
        t1, t2 = st.columns(2)
        with t1:
            st.plotly_chart(
                line_trend_chart(ts_df, x="period", y=["revenue", "profit"], y_title=f"Amount ({sym})")
            )
        with t2:
            st.plotly_chart(
                bar_chart(ts_df, x="period", y="orders", y_title="Order volume")
            )

        st.dataframe(
            ts_df,
            hide_index=True,
            column_config={
                "period": "Period",
                "revenue": st.column_config.NumberColumn("Revenue", format=f"{sym}%.2f"),
                "profit": st.column_config.NumberColumn("Profit", format=f"{sym}%.2f"),
                "orders": st.column_config.NumberColumn("Orders", format="%d"),
                "units": st.column_config.NumberColumn("Units", format="%.0f"),
                "aov": st.column_config.NumberColumn("AOV", format=f"{sym}%.2f"),
                "profit_margin_pct": st.column_config.NumberColumn("Margin %", format="%.1f%%"),
                "revenue_growth_pct": st.column_config.NumberColumn("Growth %", format="%.1f%%"),
            },
        )
    else:
        st.info("No records match the active filter.")

# Category, Weekday, Payment & Product Breakdown
row_a, row_b = st.columns(2)
with row_a:
    with st.container(border=True):
        st.subheader("Sales by category")
        cat_df = pd.DataFrame(analytics.get("by_category", []))
        if not cat_df.empty:
            st.plotly_chart(bar_chart(cat_df, x="category", y="revenue", y_title=f"Revenue ({sym})"))
with row_b:
    with st.container(border=True):
        st.subheader("Sales by weekday")
        wd_df = pd.DataFrame(analytics.get("by_weekday", []))
        if not wd_df.empty:
            st.plotly_chart(bar_chart(wd_df, x="weekday", y="total_revenue", y_title=f"Total revenue ({sym})"))

row_c, row_d = st.columns([1.4, 1])
with row_c:
    with st.container(border=True):
        st.subheader("Sales by product")
        prod_df = pd.DataFrame(analytics.get("by_product", []))
        if not prod_df.empty:
            st.dataframe(
                prod_df,
                hide_index=True,
                column_config={
                    "product_id": "SKU",
                    "product_name": "Product",
                    "category": "Category",
                    "revenue": st.column_config.NumberColumn("Revenue", format=f"{sym}%.2f"),
                    "profit": st.column_config.NumberColumn("Profit", format=f"{sym}%.2f"),
                    "units": st.column_config.NumberColumn("Units", format="%.0f"),
                    "profit_margin_pct": st.column_config.NumberColumn("Margin %", format="%.1f%%"),
                },
            )
with row_d:
    with st.container(border=True):
        st.subheader("Payment method share")
        pay_df = pd.DataFrame(analytics.get("by_payment_method", []))
        if not pay_df.empty:
            st.plotly_chart(donut_chart(pay_df, names="payment_method", values="revenue"))

# Downloadable report section
with st.container(border=True):
    st.subheader("Export filtered sales report")
    d1, d2 = st.columns(2)
    with d1:
        try:
            csv_bytes = api_request(
                "/reports/sales",
                params={"business_id": business_id, "format": "csv", "start_date": start_d, "end_date": end_d},
                raw_response=True,
            )
            st.download_button(
                "Download CSV report",
                data=csv_bytes,
                file_name=f"sales_analytics_biz_{business_id}.csv",
                mime="text/csv",
                icon=":material/download:",
            )
        except ApiError as exc:
            st.error(str(exc))
    with d2:
        try:
            xlsx_bytes = api_request(
                "/reports/sales",
                params={"business_id": business_id, "format": "xlsx", "start_date": start_d, "end_date": end_d},
                raw_response=True,
            )
            st.download_button(
                "Download Excel (.xlsx) report",
                data=xlsx_bytes,
                file_name=f"sales_analytics_biz_{business_id}.xlsx",
                mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                icon=":material/table_view:",
            )
        except ApiError as exc:
            st.error(str(exc))
