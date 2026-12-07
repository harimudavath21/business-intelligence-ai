"""Executive Dashboard page."""

from __future__ import annotations

from datetime import date, timedelta

import pandas as pd
import streamlit as st

from app.api_client import ApiError, api_request, get_active_business_id
from app.components.charts import bar_chart, donut_chart, line_trend_chart
from app.components.empty_states import render_no_data_empty_state
from app.components.metrics import currency_symbol, fmt_currency, render_kpi_cards

business_id = get_active_business_id()
if not business_id:
    st.warning("Select or create a business to view the dashboard.")
    st.stop()

# Fetch base summary first to discover available categories & date context
try:
    base_summary = api_request(
        "/dashboard/summary",
        params={"business_id": business_id},
    )
except ApiError as exc:
    st.error(str(exc))
    st.stop()

kpis_all = base_summary.get("kpis", {})
if kpis_all.get("total_orders", 0) == 0 and kpis_all.get("total_products", 0) == 0:
    render_no_data_empty_state("executive dashboard")
    st.stop()

if base_summary.get("has_sample_data"):
    with st.container(border=True):
        c_info, c_btn = st.columns([4, 1])
        with c_info:
            st.badge("Demonstration data active", icon=":material/science:", color="blue")
            st.caption(
                "You are viewing the 14-month retail demonstration dataset. "
                "Upload your own CSV/Excel files in Data Management or clear sample rows anytime."
            )
        with c_btn:
            if st.button("Clear demo data", icon=":material/delete_sweep:", key="dash_clear_demo"):
                try:
                    api_request("/data/clear-sample", method="DELETE", params={"business_id": business_id})
                    st.success("Demonstration data cleared.")
                    st.rerun()
                except ApiError as exc:
                    st.error(str(exc))

# Sidebar / Top Filters
categories = ["All"] + base_summary.get("categories", [])
with st.container(border=True):
    f1, f2, f3 = st.columns([1.2, 1.2, 1.6])
    with f1:
        preset = st.segmented_control(
            "Time window",
            options=["30D", "90D", "1Y", "All"],
            default="All",
            key="dash_time_preset",
        )
    with f2:
        selected_cat = st.selectbox("Category filter", options=categories, key="dash_cat")
    with f3:
        custom_dates = st.date_input(
            "Custom date range (optional)",
            value=(),
            key="dash_custom_dates",
        )

start_param: str | None = None
end_param: str | None = None
if isinstance(custom_dates, (tuple, list)) and len(custom_dates) == 2:
    start_param = custom_dates[0].isoformat()
    end_param = custom_dates[1].isoformat()
elif preset and preset != "All":
    # Anchor preset window on latest available transaction date if present
    recent_tx_all = base_summary.get("recent_transactions", [])
    anchor_date = (
        date.fromisoformat(recent_tx_all[0]["order_date"])
        if recent_tx_all
        else date.today()
    )
    days_map = {"30D": 30, "90D": 90, "1Y": 365}
    start_param = (anchor_date - timedelta(days=days_map[preset])).isoformat()
    end_param = anchor_date.isoformat()

filter_params = {
    "business_id": business_id,
    "start_date": start_param,
    "end_date": end_param,
    "category": None if selected_cat == "All" else selected_cat,
}

try:
    with st.spinner("Loading dashboard metrics..."):
        summary = api_request("/dashboard/summary", params=filter_params)
        revenue_data = api_request("/dashboard/revenue", params=filter_params)
except ApiError as exc:
    st.error(str(exc))
    st.stop()

sym = summary.get("business", {}).get("currency_symbol", currency_symbol("USD"))
kpis = summary.get("kpis", {})
comparison = summary.get("performance_comparison", {})
daily_trend = revenue_data.get("daily_trend", [])

render_kpi_cards(kpis, symbol=sym, comparison=comparison, daily_trend=daily_trend)

# Performance Comparison Summary
if comparison.get("has_comparison"):
    w = comparison["window_days"]
    with st.container(border=True):
        st.subheader(f"Business performance summary (latest {w} days vs prior {w} days)")
        p1, p2, p3 = st.columns(3)
        p1.metric(
            "Period revenue",
            fmt_currency(comparison["current_period_revenue"], sym),
            delta=f"{comparison['revenue_growth_pct']:+.1f}% vs prior",
        )
        p2.metric(
            "Period orders",
            f"{comparison['current_period_orders']:,}",
            delta=f"{comparison['orders_growth_pct']:+.1f}% vs prior",
        )
        p3.metric(
            "Period profit",
            fmt_currency(comparison["current_period_profit"], sym),
            delta=f"{comparison['profit_growth_pct']:+.1f}% vs prior",
        )

# Row 1: Revenue Trends + Category Mix
col_left, col_right = st.columns([1.6, 1])
with col_left:
    with st.container(border=True):
        st.subheader("Revenue trend")
        trend_view = st.segmented_control(
            "Trend granularity",
            options=["Daily", "Monthly"],
            default="Daily",
            label_visibility="collapsed",
            key="dash_trend_gran",
        )
        if trend_view == "Monthly":
            m_df = pd.DataFrame(revenue_data.get("monthly_trend", []))
            if not m_df.empty:
                st.plotly_chart(
                    line_trend_chart(m_df, x="month", y=["revenue", "profit"], y_title=f"Amount ({sym})")
                )
            else:
                st.info("No monthly trend data for selected filter.")
        else:
            d_df = pd.DataFrame(daily_trend)
            if not d_df.empty:
                st.plotly_chart(
                    line_trend_chart(d_df, x="date", y=["revenue", "profit"], y_title=f"Amount ({sym})")
                )
            else:
                st.info("No daily trend data for selected filter.")

with col_right:
    with st.container(border=True):
        st.subheader("Sales by category")
        cat_df = pd.DataFrame(revenue_data.get("by_category", []))
        if not cat_df.empty:
            st.plotly_chart(donut_chart(cat_df, names="category", values="revenue"))
        else:
            st.info("No category sales data available.")

# Row 2: Sales by Weekday & Sales by Product
c2_left, c2_right = st.columns(2)
with c2_left:
    with st.container(border=True):
        st.subheader("Revenue by day of week")
        wd_df = pd.DataFrame(revenue_data.get("by_weekday", []))
        if not wd_df.empty:
            st.plotly_chart(
                bar_chart(wd_df, x="weekday", y="avg_daily_revenue", y_title=f"Avg daily revenue ({sym})")
            )
        else:
            st.info("No weekday distribution available.")

with c2_right:
    with st.container(border=True):
        st.subheader("Sales by product (top 10 revenue)")
        prod_df = pd.DataFrame(revenue_data.get("by_product", [])).head(10)
        if not prod_df.empty:
            st.plotly_chart(
                bar_chart(
                    prod_df.sort_values("revenue", ascending=True),
                    x="product_name",
                    y="revenue",
                    horizontal=True,
                    y_title=f"Revenue ({sym})",
                )
            )
        else:
            st.info("No product revenue data available.")

# Row 3: Top-Selling vs Low-Performing Products
c3_left, c3_right = st.columns(2)
with c3_left:
    with st.container(border=True):
        st.subheader("Top-selling products")
        top_df = pd.DataFrame(revenue_data.get("top_products", []))
        if not top_df.empty:
            st.dataframe(
                top_df[["product_name", "category", "units_sold", "revenue", "profit"]],
                hide_index=True,
                column_config={
                    "product_name": "Product",
                    "category": "Category",
                    "units_sold": st.column_config.NumberColumn("Units sold", format="%.0f"),
                    "revenue": st.column_config.NumberColumn("Revenue", format=f"{sym}%.2f"),
                    "profit": st.column_config.NumberColumn("Profit", format=f"{sym}%.2f"),
                },
            )
        else:
            st.info("No product sales recorded.")

with c3_right:
    with st.container(border=True):
        st.subheader("Low-performing products")
        low_df = pd.DataFrame(revenue_data.get("low_performing_products", []))
        if not low_df.empty:
            st.dataframe(
                low_df[["product_name", "category", "units_sold", "revenue", "profit"]],
                hide_index=True,
                column_config={
                    "product_name": "Product",
                    "category": "Category",
                    "units_sold": st.column_config.NumberColumn("Units sold", format="%.0f"),
                    "revenue": st.column_config.NumberColumn("Revenue", format=f"{sym}%.2f"),
                    "profit": st.column_config.NumberColumn("Profit", format=f"{sym}%.2f"),
                },
            )
        else:
            st.info("No low-performing product data.")

# Row 4: AI Business Insights & Inventory Alerts
c4_left, c4_right = st.columns([1.15, 1])
with c4_left:
    with st.container(border=True):
        st.subheader("AI business insights")
        insights = summary.get("ai_insights", [])
        if not insights:
            st.caption("Insights will appear once sales history is recorded.")
        for item in insights:
            itype = item.get("type", "info")
            color = {"positive": "green", "warning": "orange", "critical": "red"}.get(itype, "blue")
            with st.container(border=True):
                st.badge(item.get("title", "Insight"), color=color)
                st.write(item.get("insight", ""))
                st.caption(f"Recommended action: {item.get('recommendation', '')}")

with c4_right:
    with st.container(border=True):
        st.subheader("Inventory alerts")
        alerts = summary.get("inventory_alerts", [])
        if alerts:
            alerts_df = pd.DataFrame(alerts)[
                ["product_name", "current_stock", "days_until_stockout", "status", "recommended_reorder_qty"]
            ]
            st.dataframe(
                alerts_df,
                hide_index=True,
                column_config={
                    "product_name": "Product",
                    "current_stock": st.column_config.NumberColumn("Stock", format="%.0f"),
                    "days_until_stockout": st.column_config.NumberColumn("Days left", format="%.1f"),
                    "status": "Status",
                    "recommended_reorder_qty": st.column_config.NumberColumn("Reorder qty", format="%d"),
                },
            )
        else:
            st.success("All tracked SKUs are within optimal stock thresholds.")

# Row 5: Recent Transactions + Quick Sale Entry
with st.container(border=True):
    st.subheader("Recent transactions")
    tx_df = pd.DataFrame(summary.get("recent_transactions", []))
    if not tx_df.empty:
        st.dataframe(
            tx_df[
                [
                    "transaction_id",
                    "order_date",
                    "product_name",
                    "category",
                    "quantity",
                    "total_amount",
                    "profit",
                    "payment_method",
                ]
            ],
            hide_index=True,
            column_config={
                "transaction_id": "Order ID",
                "order_date": "Date",
                "product_name": "Product",
                "category": "Category",
                "quantity": st.column_config.NumberColumn("Qty", format="%.0f"),
                "total_amount": st.column_config.NumberColumn("Total", format=f"{sym}%.2f"),
                "profit": st.column_config.NumberColumn("Profit", format=f"{sym}%.2f"),
                "payment_method": "Payment",
            },
        )

    with st.expander("Record a live sale transaction", icon=":material/add_shopping_cart:"):
        with st.form("quick_sale_form"):
            q1, q2, q3 = st.columns(3)
            with q1:
                s_date = st.date_input("Order date", value=date.today())
                s_pid = st.text_input("Product ID / SKU", placeholder="SKU-101")
            with q2:
                s_pname = st.text_input("Product name", placeholder="Organic Whole Milk 1L")
                s_cat = st.text_input("Category", value="Dairy & Bakery")
            with q3:
                s_qty = st.number_input("Quantity", min_value=1.0, value=1.0, step=1.0)
                s_price = st.number_input("Unit price", min_value=0.0, value=4.0, step=0.25)
            s_pay = st.selectbox(
                "Payment method",
                options=["UPI / Digital Wallet", "Credit Card", "Debit Card", "Cash"],
            )
            add_sale_btn = st.form_submit_button("Save transaction", type="primary")
        if add_sale_btn:
            if not s_pid.strip() or not s_pname.strip():
                st.error("Product ID and Product Name are required.")
            else:
                try:
                    api_request(
                        "/sales",
                        method="POST",
                        params={"business_id": business_id},
                        json_body={
                            "order_date": s_date.isoformat(),
                            "product_id": s_pid.strip(),
                            "product_name": s_pname.strip(),
                            "category": s_cat.strip() or "Uncategorized",
                            "quantity": s_qty,
                            "unit_price": s_price,
                            "payment_method": s_pay,
                        },
                    )
                    st.success("Transaction recorded and inventory updated!")
                    st.rerun()
                except ApiError as exc:
                    st.error(str(exc))
