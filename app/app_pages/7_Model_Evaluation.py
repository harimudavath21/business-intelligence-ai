import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT_DIR))

import streamlit as st

from app.auth_ui import require_login
import pandas as pd
import plotly.express as px

from ml.feature_engineering import prepare_daily_sales
from ml.evaluate import evaluate_sales_model

st.set_page_config(
    page_title="Model Evaluation",
    page_icon="ðŸ“ˆ",
    layout="wide"
)

require_login()

st.title("ðŸ“ˆ AI Model Evaluation")
st.caption("Measure the accuracy of your sales forecasting models.")

if "sales_df" in st.session_state:
    df = st.session_state["sales_df"].copy()
else:
    sample_path = ROOT_DIR / "data" / "sample" / "retail_sales.csv"
    df = pd.read_csv(sample_path)

st.subheader("Evaluation Configuration")

st.write("Training data: 80% | Testing data: 20%")

if st.button("Evaluate Forecasting Model", type="primary"):

    try:
        with st.spinner("Evaluating forecasting models..."):

            daily_data = prepare_daily_sales(df)

            metrics, comparison = evaluate_sales_model(daily_data)

            st.session_state["evaluation_metrics"] = metrics
            st.session_state["evaluation_comparison"] = comparison

        st.success("Evaluation completed successfully!")

    except Exception as e:
        st.error(f"Evaluation error: {e}")


if "evaluation_metrics" in st.session_state:

    metrics = st.session_state["evaluation_metrics"]
    comparison = st.session_state["evaluation_comparison"]

    st.subheader("Model Performance")

    st.dataframe(
        metrics,
        use_container_width=True,
        hide_index=True
    )

    valid_metrics = metrics.dropna(subset=["WAPE (%)"])

    if not valid_metrics.empty:

        best = valid_metrics.loc[
            valid_metrics["WAPE (%)"].idxmin()
        ]

        st.metric(
            "Best Model by WAPE",
            best["Model"],
            f"{best['WAPE (%)']}%"
        )

    st.info(
        "Lower MAE, RMSE and WAPE generally indicate better accuracy."
    )

    st.subheader("Actual vs Predicted Revenue")

    chart_data = comparison.melt(
        id_vars=["date"],
        value_vars=[
            "actual_revenue",
            "xgboost_prediction",
            "baseline_prediction"
        ],
        var_name="series",
        value_name="revenue"
    )

    fig = px.line(
        chart_data,
        x="date",
        y="revenue",
        color="series",
        markers=True
    )

    fig.update_layout(
        xaxis_title="Date",
        yaxis_title="Revenue (â‚¹)"
    )

    st.plotly_chart(fig, use_container_width=True)

    st.subheader("Detailed Predictions")

    st.dataframe(
        comparison,
        use_container_width=True,
        hide_index=True
    )

    csv = comparison.to_csv(index=False).encode("utf-8")

    st.download_button(
        "Download Evaluation Results",
        data=csv,
        file_name="model_evaluation.csv",
        mime="text/csv"
    )

else:
    st.info("Click the evaluation button to begin.")
