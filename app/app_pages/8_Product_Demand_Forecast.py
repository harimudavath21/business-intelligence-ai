import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT_DIR))

import streamlit as st

from app.auth_ui import require_login
import pandas as pd
import plotly.express as px

from ml.product_forecast import forecast_product_demand
from ml.event_intelligence import apply_event_forecast
from app.auth_ui import api_request


st.set_page_config(
    page_title="Product Demand Forecast",
    page_icon="📦",
    layout="wide"
)

require_login()

st.title("📦 Product-Level Demand Forecast")
st.caption(
    "Estimate future product demand and expected product revenue."
)

# Retrieve sales data
if "sales_df" in st.session_state:

    df = st.session_state["sales_df"].copy()

else:

    sample_path = ROOT_DIR / "data" / "sample" / "retail_sales.csv"
    df = pd.read_csv(sample_path)

if df.empty:
    st.warning("No sales data available. Upload a dataset first.")
    st.stop()

# Forecast period
forecast_days = st.selectbox(
    "Select forecast period",
    [7, 14, 30, 60, 90, 180, 365],
    index=0
)

if st.button("Generate Product Demand Forecast", type="primary"):

    try:

        with st.spinner("Analyzing product sales..."):

            predictions = forecast_product_demand(
                df,
                days=forecast_days
            )
            selected_business = st.session_state.get("selected_business")
            business_id = st.session_state.get("selected_business_id")
            try:
                events = api_request(
                    f"/events?business_id={business_id}",
                    method="GET",
                    token=st.session_state.get("access_token"),
                )
            except (ValueError, ConnectionError):
                events = []
            predictions = apply_event_forecast(
                predictions,
                country=(
                    selected_business.get("country", "India")
                    if selected_business else "India"
                ),
                events=events,
            )

            st.session_state["product_forecast"] = predictions

        st.success("Product demand forecast generated!")

    except Exception as e:

        st.error(f"Forecasting error: {e}")


# Display results
if "product_forecast" in st.session_state:

    predictions = st.session_state["product_forecast"].copy()

    summary = (
        predictions.groupby(
            ["product_id", "product_name", "category"],
            as_index=False
        )
        .agg(
            forecast_quantity=("predicted_quantity", "sum"),
            forecast_revenue=("predicted_revenue", "sum")
        )
        .sort_values("forecast_quantity", ascending=False)
    )

    st.subheader("Product Forecast Overview")

    total_units = summary["forecast_quantity"].sum()
    total_revenue = summary["forecast_revenue"].sum()

    col1, col2, col3 = st.columns(3)

    col1.metric(
        "Products Analyzed",
        len(summary)
    )

    col2.metric(
        "Expected Units",
        f"{total_units:,.0f}"
    )

    col3.metric(
        "Expected Revenue",
        f"â‚¹{total_revenue:,.2f}"
    )

    st.divider()

    st.subheader("Products with Highest Expected Demand")

    st.dataframe(
        summary.rename(columns={
            "product_id": "Product ID",
            "product_name": "Product",
            "category": "Category",
            "forecast_quantity": "Expected Units",
            "forecast_revenue": "Expected Revenue (â‚¹)"
        }),
        use_container_width=True,
        hide_index=True
    )

    st.subheader("Expected Demand by Product")

    fig = px.bar(
        summary,
        x="product_name",
        y="forecast_quantity",
        color="category",
        title="Total Predicted Product Demand"
    )

    fig.update_layout(
        xaxis_title="Product",
        yaxis_title="Expected Units"
    )

    st.plotly_chart(
        fig,
        use_container_width=True
    )

    st.subheader("Daily Product Forecast")

    st.dataframe(
        predictions,
        use_container_width=True,
        hide_index=True
    )

    csv = predictions.to_csv(index=False).encode("utf-8")

    st.download_button(
        "Download Product Forecast",
        data=csv,
        file_name="product_demand_forecast.csv",
        mime="text/csv"
    )

else:

    st.info(
        "Choose a forecast period and click Generate Product Demand Forecast."
    )

st.caption(
    "Method: average daily product sales over the latest 7 calendar days. "
    "This is a baseline estimate, not a validated machine-learning prediction."
)
