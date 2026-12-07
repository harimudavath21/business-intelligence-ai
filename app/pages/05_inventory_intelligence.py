"""Inventory Intelligence and Replenishment Recommendations page."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from app.api_client import ApiError, api_request, get_active_business, get_active_business_id
from app.components.charts import bar_chart
from app.components.empty_states import render_no_data_empty_state
from app.components.metrics import currency_symbol, fmt_currency

business_id = get_active_business_id()
active_biz = get_active_business() or {}
sym = currency_symbol(active_biz.get("currency"))

if not business_id:
    st.warning("Select a business to view inventory intelligence.")
    st.stop()

with st.container(border=True):
    c1, c2 = st.columns([1.2, 1.8])
    with c1:
        use_override = st.checkbox("Override supplier lead time for simulation", value=False)
        lead_override = (
            st.slider("Simulated lead time (days)", min_value=1, max_value=30, value=7)
            if use_override
            else None
        )
    with c2:
        status_filter = st.pills(
            "Filter stock status",
            options=["Out of Stock", "Critical", "Low Stock", "Optimal", "Overstocked"],
            selection_mode="multi",
            default=["Out of Stock", "Critical", "Low Stock", "Optimal", "Overstocked"],
        )

try:
    with st.spinner("Computing inventory velocity & reorder recommendations..."):
        intel = api_request(
            "/inventory",
            params={"business_id": business_id, "lead_time_override": lead_override},
        )
except ApiError as exc:
    st.error(str(exc))
    st.stop()

summary = intel.get("summary", {})
items = intel.get("items", [])

if summary.get("total_skus", 0) == 0:
    render_no_data_empty_state("inventory intelligence")
    st.stop()

with st.container(horizontal=True):
    st.metric("Total SKUs", f"{summary.get('total_skus', 0)}", border=True)
    st.metric("Out of stock", f"{summary.get('out_of_stock_count', 0)}", border=True)
    st.metric("Critical / low stock", f"{summary.get('critical_count', 0) + summary.get('low_stock_count', 0)}", border=True)
    st.metric("Overstocked", f"{summary.get('overstocked_count', 0)}", border=True)
    st.metric("Inventory cost value", fmt_currency(summary.get("total_inventory_value", 0.0), sym), border=True)
    st.metric("Inventory turnover", f"{summary.get('inventory_turnover', 0.0):.2f}x", border=True)

items_df = pd.DataFrame(items)
if status_filter:
    filtered_df = items_df[items_df["status"].isin(status_filter)]
else:
    filtered_df = items_df

with st.container(border=True):
    st.subheader("Stock levels, stockout estimates & reorder recommendations")
    st.dataframe(
        filtered_df[
            [
                "product_id",
                "product_name",
                "category",
                "current_stock",
                "minimum_stock",
                "daily_sales_velocity",
                "days_until_stockout",
                "reorder_point",
                "recommended_reorder_qty",
                "stock_value",
                "status",
                "recommended_action",
            ]
        ],
        hide_index=True,
        column_config={
            "product_id": "SKU",
            "product_name": "Product",
            "category": "Category",
            "current_stock": st.column_config.NumberColumn("Stock", format="%.0f"),
            "minimum_stock": st.column_config.NumberColumn("Min stock", format="%.0f"),
            "daily_sales_velocity": st.column_config.NumberColumn("Daily velocity", format="%.2f"),
            "days_until_stockout": st.column_config.NumberColumn("Days to stockout", format="%.1f"),
            "reorder_point": st.column_config.NumberColumn("Reorder pt", format="%.0f"),
            "recommended_reorder_qty": st.column_config.NumberColumn("Reorder qty", format="%d"),
            "stock_value": st.column_config.NumberColumn("Cost value", format=f"{sym}%.2f"),
            "status": "Status",
            "recommended_action": "Recommended action",
        },
    )

col_val, col_adj = st.columns([1.2, 1])
with col_val:
    with st.container(border=True):
        st.subheader("Inventory valuation by category")
        cat_val = (
            items_df.groupby("category", as_index=False)["stock_value"]
            .sum()
            .sort_values("stock_value", ascending=False)
        )
        st.plotly_chart(bar_chart(cat_val, x="category", y="stock_value", y_title=f"Cost value ({sym})"))

with col_adj:
    with st.container(border=True):
        st.subheader("Record stock movement / replenishment")
        with st.form("inventory_movement_form"):
            sku_opts = items_df["product_id"].tolist()
            sel_sku = st.selectbox("Product SKU", options=sku_opts)
            m1, m2 = st.columns(2)
            with m1:
                s_in = st.number_input("Stock in (received)", min_value=0.0, value=25.0, step=1.0)
            with m2:
                s_out = st.number_input("Stock out (damaged/issued)", min_value=0.0, value=0.0, step=1.0)
            notes = st.text_input("Notes", value="Supplier replenishment")
            if st.form_submit_button("Apply stock movement", type="primary"):
                try:
                    api_request(
                        "/inventory",
                        method="POST",
                        params={"business_id": business_id},
                        json_body={
                            "product_id": sel_sku,
                            "stock_in": s_in,
                            "stock_out": s_out,
                            "notes": notes,
                        },
                    )
                    st.success(f"Stock updated for {sel_sku}.")
                    st.rerun()
                except ApiError as exc:
                    st.error(str(exc))

movements = intel.get("movements", [])
if movements:
    with st.container(border=True):
        st.subheader("Recent stock movement ledger")
        st.dataframe(
            pd.DataFrame(movements)[
                ["inventory_id", "transaction_date", "product_id", "product_name", "stock_in", "stock_out", "available_stock", "notes"]
            ],
            hide_index=True,
        )
