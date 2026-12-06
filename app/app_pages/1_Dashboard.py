import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT_DIR))

import pandas as pd
import plotly.express as px
import streamlit as st

from app.auth_ui import require_login
from ml.industry_intelligence import build_industry_recommendations


st.set_page_config(
    page_title="Business Dashboard",
    page_icon="📈",
    layout="wide",
)

require_login()

selected_business = st.session_state.get("selected_business")
business_id = st.session_state.get("selected_business_id")

if not selected_business or not business_id:
    st.warning("Please select a business from the Main page.")
    st.stop()

st.title("Business Dashboard")
st.caption(selected_business["business_name"])

sales_df = st.session_state.get("sales_df")
sales_business_id = st.session_state.get("sales_business_id")

if sales_df is None or sales_df.empty or sales_business_id != business_id:
    st.info("Upload a sales file on the Main page to populate this dashboard.")
    st.stop()

df = sales_df.copy()
df["date"] = pd.to_datetime(df["date"], errors="coerce")
df["revenue"] = pd.to_numeric(df["revenue"], errors="coerce")
df["quantity"] = pd.to_numeric(df["quantity"], errors="coerce")
df = df.dropna(subset=["date", "revenue", "quantity"])

currency = selected_business.get("currency", "INR")
total_revenue = df["revenue"].sum()
total_units = df["quantity"].sum()
total_orders = df["transaction_id"].nunique() if "transaction_id" in df else len(df)
total_products = df["product_id"].nunique() if "product_id" in df else 0

with st.container(horizontal=True):
    st.metric("Revenue", f"{currency} {total_revenue:,.2f}", border=True)
    st.metric("Orders", f"{total_orders:,}", border=True)
    st.metric("Units sold", f"{total_units:,.0f}", border=True)
    st.metric("Products", f"{total_products:,}", border=True)

col1, col2 = st.columns(2)

daily = df.groupby(df["date"].dt.normalize(), as_index=False)["revenue"].sum()
with col1:
    st.subheader("Revenue trend")
    st.plotly_chart(
        px.line(daily, x="date", y="revenue", markers=True),
        width="stretch",
    )

if "category" in df:
    category = df.groupby("category", as_index=False)["revenue"].sum()
    category = category.sort_values("revenue", ascending=False)
    with col2:
        st.subheader("Revenue by category")
        st.plotly_chart(
            px.bar(category, x="category", y="revenue", color="category"),
            width="stretch",
        )

st.subheader("Top products")
if "product_name" in df:
    top_products = (
        df.groupby("product_name", as_index=False)
        .agg(revenue=("revenue", "sum"), quantity=("quantity", "sum"))
        .sort_values("revenue", ascending=False)
        .head(10)
    )
    st.dataframe(top_products, hide_index=True, width="stretch")

inventory_report = st.session_state.get("inventory_report")
recommendations = build_industry_recommendations(
    selected_business.get("industry"),
    selected_business.get("business_type"),
    inventory_report,
)

st.subheader("Industry recommendations")
for recommendation in recommendations:
    st.info(recommendation)
