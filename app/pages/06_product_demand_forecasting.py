"""Product & Category Demand Forecasting page."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from app.api_client import ApiError, api_request, get_active_business_id
from app.components.charts import bar_chart
from app.components.empty_states import render_no_data_empty_state

business_id = get_active_business_id()
if not business_id:
    st.warning("Select a business to view demand forecasts.")
    st.stop()

with st.container(border=True):
    horizon_opt = st.segmented_control(
        "Primary demand view",
        options=["7-day demand", "30-day demand"],
        default="30-day demand",
        key="df_horizon_sel",
    )
target_col = "predicted_7d_units" if horizon_opt == "7-day demand" else "predicted_30d_units"
horizon_label = "7 days" if horizon_opt == "7-day demand" else "30 days"

try:
    with st.spinner("Generating product & category demand forecasts..."):
        demand = api_request(
            "/forecast/demand",
            params={"business_id": business_id, "horizon_days": 30},
            timeout=90,
        )
except ApiError as exc:
    st.error(str(exc))
    st.stop()

products = demand.get("products", [])
categories = demand.get("categories", [])

if not products:
    render_no_data_empty_state("product demand forecasting")
    st.stop()

if not demand.get("sufficient_data"):
    st.warning(demand.get("message", "Insufficient data for demand forecasting."))
    st.stop()

prod_df = pd.DataFrame(products)
cat_df = pd.DataFrame(categories)

with st.container(horizontal=True):
    st.metric("Products forecasted", f"{len(prod_df)}", border=True)
    st.metric(
        f"Total predicted demand ({horizon_label})",
        f"{prod_df[target_col].sum():,.0f} units",
        border=True,
    )
    rising_cnt = int((prod_df["trend"] == "Rising").sum())
    declining_cnt = int((prod_df["trend"] == "Declining").sum())
    st.metric("Rising demand SKUs", f"{rising_cnt}", border=True)
    st.metric("Declining demand SKUs", f"{declining_cnt}", border=True)

c1, c2 = st.columns([1.3, 1])
with c1:
    with st.container(border=True):
        st.subheader(f"Predicted product demand (next {horizon_label})")
        top_chart_df = prod_df.sort_values(target_col, ascending=True).tail(15)
        st.plotly_chart(
            bar_chart(
                top_chart_df,
                x="product_name",
                y=target_col,
                color="trend",
                horizontal=True,
                y_title="Predicted units",
            )
        )
with c2:
    with st.container(border=True):
        st.subheader(f"Category-wise demand forecast ({horizon_label})")
        st.plotly_chart(
            bar_chart(
                cat_df.sort_values(target_col, ascending=False),
                x="category",
                y=target_col,
                y_title="Predicted units",
            )
        )

hi_col, lo_col = st.columns(2)
with hi_col:
    with st.container(border=True):
        st.subheader("High-demand products")
        hi_df = pd.DataFrame(demand.get("high_demand_products", []))
        st.dataframe(
            hi_df[["product_name", "category", "predicted_7d_units", "predicted_30d_units", "demand_growth_pct", "trend"]],
            hide_index=True,
        )
with lo_col:
    with st.container(border=True):
        st.subheader("Low-demand products")
        lo_df = pd.DataFrame(demand.get("low_demand_products", []))
        st.dataframe(
            lo_df[["product_name", "category", "predicted_7d_units", "predicted_30d_units", "demand_growth_pct", "trend"]],
            hide_index=True,
        )

with st.container(border=True):
    st.subheader("Complete SKU demand forecast schedule")
    st.dataframe(
        prod_df[
            [
                "product_id",
                "product_name",
                "category",
                "recent_daily_avg",
                "predicted_daily_avg",
                "predicted_7d_units",
                "predicted_30d_units",
                "demand_growth_pct",
                "trend",
                "method",
            ]
        ],
        hide_index=True,
        column_config={
            "product_id": "SKU",
            "product_name": "Product",
            "category": "Category",
            "recent_daily_avg": st.column_config.NumberColumn("Recent daily avg", format="%.2f"),
            "predicted_daily_avg": st.column_config.NumberColumn("Predicted daily avg", format="%.2f"),
            "predicted_7d_units": st.column_config.NumberColumn("7d units", format="%.1f"),
            "predicted_30d_units": st.column_config.NumberColumn("30d units", format="%.1f"),
            "demand_growth_pct": st.column_config.NumberColumn("Momentum", format="%+.1f%%"),
            "trend": "Trend",
            "method": "Model",
        },
    )
