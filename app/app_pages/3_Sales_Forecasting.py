
import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT_DIR))

import streamlit as st
import pandas as pd
import plotly.express as px

from app.auth_ui import require_login
from ml.feature_engineering import prepare_daily_sales
from ml.predict import forecast_sales
from ml.event_intelligence import apply_event_forecast
from app.auth_ui import api_request


st.set_page_config(
    page_title="AI Sales Forecasting",
    page_icon="🔮",
    layout="wide",
)

require_login()

st.title("🔮 AI Sales Forecasting")
st.caption(
    "Predict upcoming revenue and identify potentially high-sales days."
)

# --------------------------------------------------
# BUSINESS VALIDATION
# --------------------------------------------------

selected_business = st.session_state.get("selected_business")
selected_business_id = st.session_state.get("selected_business_id")

if not selected_business or not selected_business_id:
    st.warning("Please select a business from the Main page first.")
    st.stop()

st.subheader(
    f"Business: {selected_business['business_name']}"
)

# Only use data belonging to the currently selected business.
df = st.session_state.get("sales_df")
sales_business_id = st.session_state.get("sales_business_id")

if df is None or sales_business_id != selected_business_id:
    st.info(
        "No sales data is available for this business. "
        "Go to the Main page and upload its sales CSV or Excel file."
    )
    st.stop()

if df.empty:
    st.warning("The uploaded sales dataset is empty.")
    st.stop()

# Currency comes from the selected business.
currency = selected_business.get("currency", "INR")

if currency.upper() == "INR":
    currency_symbol = "\u20B9"
else:
    currency_symbol = currency + " "

# --------------------------------------------------
# HISTORICAL SALES
# --------------------------------------------------

try:
    daily_data = prepare_daily_sales(df)

    if daily_data.empty:
        st.warning("No usable daily sales records were found.")
        st.stop()

    # Clear old forecast when business or source data changes.
    forecast_business_id = st.session_state.get(
        "sales_forecast_business_id"
    )

    if forecast_business_id != selected_business_id:
        st.session_state.pop("sales_forecast", None)
        st.session_state.pop("sales_forecast_business_id", None)

    st.subheader("Historical Sales Overview")

    col1, col2, col3 = st.columns(3)

    col1.metric(
        "Historical Revenue",
        f"{currency_symbol}{daily_data['revenue'].sum():,.2f}",
    )

    col2.metric(
        "Historical Sales Days",
        len(daily_data),
    )

    col3.metric(
        "Average Daily Revenue",
        f"{currency_symbol}{daily_data['revenue'].mean():,.2f}",
    )

    st.divider()

    # --------------------------------------------------
    # FORECAST SETTINGS
    # --------------------------------------------------

    st.subheader("Forecast Settings")

    forecast_days = st.selectbox(
        "Select forecast period",
        [7, 14, 30, 60, 90, 180, 365],
        index=0,
    )

    if st.button(
        "Generate AI Sales Forecast",
        type="primary",
    ):

        with st.spinner(
            "Analyzing historical sales and generating forecast..."
        ):

            predictions = forecast_sales(
                daily_data,
                days=forecast_days,
            )
            try:
                events = api_request(
                    f"/events?business_id={selected_business_id}",
                    method="GET",
                    token=st.session_state.get("access_token"),
                )
            except (ValueError, ConnectionError):
                events = []
            predictions = apply_event_forecast(
                predictions,
                country=selected_business.get("country", "India"),
                events=events,
            )

            st.session_state["sales_forecast"] = predictions
            st.session_state["sales_forecast_business_id"] = (
                selected_business_id
            )

    # --------------------------------------------------
    # DISPLAY FORECAST
    # --------------------------------------------------

    predictions = st.session_state.get("sales_forecast")

    if (
        predictions is not None
        and st.session_state.get("sales_forecast_business_id")
        == selected_business_id
    ):

        st.subheader("Predicted Sales")

        total_forecast = predictions["predicted_revenue"].sum()

        average_forecast = predictions[
            "predicted_revenue"
        ].mean()

        col1, col2 = st.columns(2)

        col1.metric(
            "Expected Revenue",
            f"{currency_symbol}{total_forecast:,.2f}",
        )

        col2.metric(
            "Average Predicted Daily Revenue",
            f"{currency_symbol}{average_forecast:,.2f}",
        )

        methods = predictions["method"].unique()

        st.info(
            "Forecast method: " + ", ".join(methods)
        )

        # Identify above-average predicted days.
        high_sales = predictions[
            predictions["predicted_revenue"] > average_forecast
        ]

        st.subheader("Potential High-Sales Days")

        if not high_sales.empty:

            display_high_sales = high_sales.rename(
                columns={
                    "date": "Date",
                    "predicted_revenue": "Predicted Revenue",
                    "method": "Forecast Method",
                }
            ).copy()

            display_high_sales["Predicted Revenue"] = (
                display_high_sales["Predicted Revenue"]
                .map(lambda value: f"{currency_symbol}{value:,.2f}")
            )

            st.dataframe(
                display_high_sales,
                use_container_width=True,
                hide_index=True,
            )

        else:
            st.info(
                "No forecast day is above the average predicted revenue."
            )

        # --------------------------------------------------
        # FORECAST CHART
        # --------------------------------------------------

        st.subheader("Future Revenue Forecast")

        historical_chart = daily_data[
            ["date", "revenue"]
        ].copy()

        historical_chart["type"] = "Historical Revenue"

        forecast_chart = predictions[
            ["date", "predicted_revenue"]
        ].rename(
            columns={
                "predicted_revenue": "revenue"
            }
        )

        forecast_chart["type"] = "Predicted Revenue"

        combined = pd.concat(
            [historical_chart, forecast_chart],
            ignore_index=True,
        )

        fig = px.line(
            combined,
            x="date",
            y="revenue",
            color="type",
            markers=True,
            title="Historical vs Predicted Revenue",
        )

        fig.update_layout(
            xaxis_title="Date",
            yaxis_title=f"Revenue ({currency_symbol})",
        )

        st.plotly_chart(
            fig,
            use_container_width=True,
        )

        st.subheader("Forecast Details")

        st.dataframe(
            predictions,
            use_container_width=True,
            hide_index=True,
        )

        csv = predictions.to_csv(
            index=False
        ).encode("utf-8")

        st.download_button(
            "Download Forecast CSV",
            data=csv,
            file_name="sales_forecast.csv",
            mime="text/csv",
        )

except Exception as exc:
    st.error(f"Forecasting error: {exc}")
