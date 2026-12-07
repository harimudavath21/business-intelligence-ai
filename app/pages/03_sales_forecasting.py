"""AI Sales Forecasting & ML Model Evaluation page."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from app.api_client import ApiError, api_request, get_active_business, get_active_business_id
from app.components.charts import bar_chart, forecast_with_intervals_chart
from app.components.empty_states import render_no_data_empty_state
from app.components.metrics import currency_symbol, fmt_currency

business_id = get_active_business_id()
active_biz = get_active_business() or {}
sym = currency_symbol(active_biz.get("currency"))

if not business_id:
    st.warning("Select a business to run forecasting.")
    st.stop()

with st.container(border=True):
    c1, c2, c3 = st.columns([1.4, 1, 1])
    with c1:
        horizon_label = st.segmented_control(
            "Forecast horizon",
            options=["7 days", "30 days", "60 days", "90 days"],
            default="30 days",
            key="fc_horizon",
        )
    horizon_days = int((horizon_label or "30 days").split()[0])
    with c2:
        retrain_clicked = st.button(
            "Retrain ML models",
            icon=":material/model_training:",
            key="fc_retrain_btn",
        )
    with c3:
        st.caption("Chronological train/val/test split across Linear Regression, Random Forest, Gradient Boosting & XGBoost.")

try:
    with st.spinner("Running AI forecasting pipeline..."):
        fc_data = api_request(
            "/forecast/sales",
            params={
                "business_id": business_id,
                "horizon_days": horizon_days,
                "retrain": retrain_clicked,
            },
            timeout=90,
        )
except ApiError as exc:
    st.error(str(exc))
    st.stop()

if fc_data.get("history_days", 0) == 0:
    render_no_data_empty_state("AI sales forecasting")
    st.stop()

if not fc_data.get("sufficient_data"):
    st.warning(fc_data.get("message", "Insufficient historical sales data for forecasting."))
    st.stop()

with st.container(horizontal=True):
    st.metric(
        f"Projected {horizon_days}d revenue",
        fmt_currency(fc_data.get("projected_total_revenue", 0.0), sym),
        border=True,
    )
    st.metric(
        "Projected daily average",
        fmt_currency(fc_data.get("projected_daily_avg", 0.0), sym),
        border=True,
    )
    st.metric(
        "Selected model",
        fc_data.get("model_used", "N/A"),
        border=True,
    )
    st.metric(
        "Historical days analyzed",
        f"{fc_data.get('history_days', 0):,}",
        border=True,
    )

tab_forecast, tab_eval = st.tabs(
    [":material/show_chart: Forecast & peak days", ":material/analytics: Model comparison & accuracy"]
)

with tab_forecast:
    hist_df = pd.DataFrame(fc_data.get("historical_daily", []))
    fc_df = pd.DataFrame(fc_data.get("forecasts", []))

    with st.container(border=True):
        st.subheader(f"Historical vs {horizon_days}-day predicted revenue")
        st.plotly_chart(forecast_with_intervals_chart(hist_df, fc_df, currency_sym=sym))

    col_m, col_w = st.columns(2)
    with col_m:
        with st.container(border=True):
            st.subheader("Monthly revenue forecast")
            m_df = pd.DataFrame(fc_data.get("monthly_forecast", []))
            if not m_df.empty:
                st.plotly_chart(
                    bar_chart(m_df, x="month", y="predicted_revenue", y_title=f"Projected revenue ({sym})")
                )
                st.dataframe(
                    m_df,
                    hide_index=True,
                    column_config={
                        "month": "Month",
                        "predicted_revenue": st.column_config.NumberColumn("Projected", format=f"{sym}%.2f"),
                        "lower_bound": st.column_config.NumberColumn("Lower 80%", format=f"{sym}%.2f"),
                        "upper_bound": st.column_config.NumberColumn("Upper 80%", format=f"{sym}%.2f"),
                        "days": "Days covered",
                    },
                )

    with col_w:
        with st.container(border=True):
            st.subheader("Weekday sales comparison (historical vs predicted)")
            wd_df = pd.DataFrame(fc_data.get("weekday_comparison", []))
            if not wd_df.empty:
                melted = wd_df.melt(
                    id_vars=["day_name"],
                    value_vars=["historical_avg_revenue", "predicted_avg_revenue"],
                    var_name="Series",
                    value_name="Avg Revenue",
                )
                st.plotly_chart(
                    bar_chart(
                        melted,
                        x="day_name",
                        y="Avg Revenue",
                        color="Series",
                        y_title=f"Avg daily revenue ({sym})",
                    )
                )

    col_hi, col_lo = st.columns(2)
    with col_hi:
        with st.container(border=True):
            st.subheader("Expected high-sales days ahead")
            st.caption("Identified from trained model predictions above the upper quartile.")
            hi_df = pd.DataFrame(fc_data.get("high_sales_days", []))
            if not hi_df.empty:
                st.dataframe(
                    hi_df[["date", "day_name", "predicted_revenue", "upper_bound"]],
                    hide_index=True,
                    column_config={
                        "date": "Date",
                        "day_name": "Weekday",
                        "predicted_revenue": st.column_config.NumberColumn("Predicted", format=f"{sym}%.2f"),
                        "upper_bound": st.column_config.NumberColumn("Upper bound", format=f"{sym}%.2f"),
                    },
                )

    with col_lo:
        with st.container(border=True):
            st.subheader("Expected low-sales days ahead")
            st.caption("Useful for scheduling maintenance or off-peak promotional offers.")
            lo_df = pd.DataFrame(fc_data.get("low_sales_days", []))
            if not lo_df.empty:
                st.dataframe(
                    lo_df[["date", "day_name", "predicted_revenue", "lower_bound"]],
                    hide_index=True,
                    column_config={
                        "date": "Date",
                        "day_name": "Weekday",
                        "predicted_revenue": st.column_config.NumberColumn("Predicted", format=f"{sym}%.2f"),
                        "lower_bound": st.column_config.NumberColumn("Lower bound", format=f"{sym}%.2f"),
                    },
                )

    with st.container(border=True):
        st.subheader("Day-wise forecast schedule")
        st.dataframe(
            fc_df,
            hide_index=True,
            column_config={
                "date": "Date",
                "day_name": "Weekday",
                "predicted_revenue": st.column_config.NumberColumn("Predicted revenue", format=f"{sym}%.2f"),
                "lower_bound": st.column_config.NumberColumn("Lower 80%", format=f"{sym}%.2f"),
                "upper_bound": st.column_config.NumberColumn("Upper 80%", format=f"{sym}%.2f"),
            },
        )

with tab_eval:
    try:
        eval_data = api_request("/forecast/evaluation", params={"business_id": business_id})
    except ApiError as exc:
        st.error(str(exc))
        eval_data = {}

    if not eval_data.get("sufficient_data"):
        st.info(eval_data.get("message", "More historical days needed for full ML benchmarking."))
    else:
        with st.container(horizontal=True):
            st.metric("Winning model", eval_data.get("best_model", "N/A"), border=True)
            st.metric("Train rows", f"{eval_data.get('training_rows', 0)}", border=True)
            st.metric("Validation rows", f"{eval_data.get('validation_rows', 0)}", border=True)
            st.metric("Test rows", f"{eval_data.get('test_rows', 0)}", border=True)

        comp_df = pd.DataFrame(eval_data.get("comparison", []))
        if not comp_df.empty:
            with st.container(border=True):
                st.subheader("Model benchmark comparison (chronological validation & test)")
                st.dataframe(
                    comp_df,
                    hide_index=True,
                    column_config={
                        "model_name": "Model",
                        "val_mae": st.column_config.NumberColumn("Val MAE", format=f"{sym}%.2f"),
                        "val_rmse": st.column_config.NumberColumn("Val RMSE", format=f"{sym}%.2f"),
                        "val_wape": st.column_config.NumberColumn("Val WAPE", format="%.2f%%"),
                        "val_r2": st.column_config.NumberColumn("Val R²", format="%.3f"),
                        "test_mae": st.column_config.NumberColumn("Test MAE", format=f"{sym}%.2f"),
                        "test_rmse": st.column_config.NumberColumn("Test RMSE", format=f"{sym}%.2f"),
                        "test_wape": st.column_config.NumberColumn("Test WAPE", format="%.2f%%"),
                        "test_r2": st.column_config.NumberColumn("Test R²", format="%.3f"),
                    },
                )
                st.plotly_chart(
                    bar_chart(comp_df, x="model_name", y="test_rmse", y_title=f"Test RMSE ({sym})")
                )

        fi_df = pd.DataFrame(eval_data.get("feature_importances", []))
        if not fi_df.empty:
            with st.container(border=True):
                st.subheader("Top predictive features")
                st.plotly_chart(
                    bar_chart(
                        fi_df.sort_values("importance", ascending=True),
                        x="feature",
                        y="importance",
                        horizontal=True,
                        y_title="Relative importance",
                    )
                )
