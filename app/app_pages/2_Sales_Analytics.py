
import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT_DIR))

import streamlit as st
import pandas as pd
import plotly.express as px

from app.auth_ui import require_login


st.set_page_config(
    page_title="Sales Analytics",
    page_icon="📊",
    layout="wide"
)

require_login()

st.title("📊 Sales Analytics")
st.caption("Analyze revenue, orders, products, and sales trends.")

# --------------------------------------------------
# 1. Validate selected business
# --------------------------------------------------

selected_business = st.session_state.get("selected_business")
selected_business_id = st.session_state.get("selected_business_id")

if not selected_business or not selected_business_id:
    st.warning("Please select a business from the Main Dashboard.")
    st.stop()

df = st.session_state.get("sales_df")
sales_business_id = st.session_state.get("sales_business_id")

if df is None or sales_business_id != selected_business_id:
    st.warning(
        "No sales data is available for this business. "
        "Upload a CSV or Excel sales file from the Main Dashboard."
    )
    st.stop()

df = df.copy()

if df.empty:
    st.warning("The uploaded sales dataset is empty.")
    st.stop()

# --------------------------------------------------
# 2. Validate required columns
# --------------------------------------------------

required_columns = [
    "date",
    "product_name",
    "category",
    "quantity",
    "revenue"
]

missing_columns = [
    column for column in required_columns
    if column not in df.columns
]

if missing_columns:
    st.error(
        "Missing required columns: "
        + ", ".join(missing_columns)
    )
    st.stop()

# --------------------------------------------------
# 3. Clean and prepare data
# --------------------------------------------------

try:
    df["date"] = pd.to_datetime(df["date"], errors="coerce")
    df["quantity"] = pd.to_numeric(
        df["quantity"], errors="coerce"
    )
    df["revenue"] = pd.to_numeric(
        df["revenue"], errors="coerce"
    )

    df = df.dropna(
        subset=["date", "quantity", "revenue"]
    )

    if df.empty:
        st.error("No valid sales records found.")
        st.stop()

    df["product_name"] = (
        df["product_name"].fillna("Unknown")
    )
    df["category"] = (
        df["category"].fillna("Uncategorized")
    )

    df["date_only"] = df["date"].dt.date

    # Currency formatting
    currency = selected_business.get("currency", "INR")

    if currency.upper() == "INR":
        currency_symbol = "\u20B9"
    else:
        currency_symbol = currency + " "

    # --------------------------------------------------
    # 4. Business filters
    # --------------------------------------------------

    st.subheader("Sales Filters")

    col1, col2 = st.columns(2)

    with col1:
        start_date = st.date_input(
            "Start date",
            value=df["date_only"].min(),
            min_value=df["date_only"].min(),
            max_value=df["date_only"].max()
        )

    with col2:
        end_date = st.date_input(
            "End date",
            value=df["date_only"].max(),
            min_value=df["date_only"].min(),
            max_value=df["date_only"].max()
        )

    if start_date > end_date:
        st.error("Start date cannot be after end date.")
        st.stop()

    filtered_df = df[
        (df["date_only"] >= start_date)
        & (df["date_only"] <= end_date)
    ].copy()

    if filtered_df.empty:
        st.warning("No sales records found for this date range.")
        st.stop()

    # --------------------------------------------------
    # 5. KPI metrics
    # --------------------------------------------------

    total_revenue = filtered_df["revenue"].sum()
    total_units = filtered_df["quantity"].sum()

    if "transaction_id" in filtered_df.columns:
        total_orders = filtered_df["transaction_id"].nunique()
    else:
        total_orders = len(filtered_df)

    total_products = filtered_df["product_name"].nunique()

    average_order_value = (
        total_revenue / total_orders
        if total_orders > 0 else 0
    )

    st.subheader("Business Performance")

    c1, c2, c3, c4, c5 = st.columns(5)

    c1.metric(
        "Total Revenue",
        f"{currency_symbol}{total_revenue:,.2f}"
    )

    c2.metric("Total Orders", f"{total_orders:,}")
    c3.metric("Products Sold", f"{total_products:,}")
    c4.metric("Units Sold", f"{total_units:,.0f}")

    c5.metric(
        "Average Order Value",
        f"{currency_symbol}{average_order_value:,.2f}"
    )

    st.divider()

    # --------------------------------------------------
    # 6. Daily revenue trend
    # --------------------------------------------------

    st.subheader("Daily Revenue Trend")

    daily_sales = (
        filtered_df.groupby("date_only", as_index=False)
        .agg(
            revenue=("revenue", "sum"),
            quantity=("quantity", "sum")
        )
        .sort_values("date_only")
    )

    daily_chart = px.line(
        daily_sales,
        x="date_only",
        y="revenue",
        markers=True,
        title="Revenue by Date",
        labels={
            "date_only": "Date",
            "revenue": f"Revenue ({currency_symbol})"
        }
    )

    st.plotly_chart(daily_chart, use_container_width=True)

    # --------------------------------------------------
    # 7. Product performance
    # --------------------------------------------------

    st.subheader("Product Performance")

    product_sales = (
        filtered_df.groupby("product_name", as_index=False)
        .agg(
            revenue=("revenue", "sum"),
            quantity=("quantity", "sum")
        )
        .sort_values("revenue", ascending=False)
    )

    left, right = st.columns(2)

    with left:
        product_chart = px.bar(
            product_sales,
            x="product_name",
            y="revenue",
            title="Revenue by Product",
            labels={
                "product_name": "Product",
                "revenue": f"Revenue ({currency_symbol})"
            }
        )

        st.plotly_chart(
            product_chart,
            use_container_width=True
        )

    with right:
        quantity_chart = px.pie(
            product_sales,
            names="product_name",
            values="quantity",
            title="Units Sold by Product",
            hole=0.4
        )

        st.plotly_chart(
            quantity_chart,
            use_container_width=True
        )

    # --------------------------------------------------
    # 8. Category analysis
    # --------------------------------------------------

    st.subheader("Category Performance")

    category_sales = (
        filtered_df.groupby("category", as_index=False)
        .agg(
            revenue=("revenue", "sum"),
            quantity=("quantity", "sum")
        )
        .sort_values("revenue", ascending=False)
    )

    category_chart = px.bar(
        category_sales,
        x="category",
        y="revenue",
        color="category",
        title="Revenue by Category",
        labels={
            "category": "Category",
            "revenue": f"Revenue ({currency_symbol})"
        }
    )

    st.plotly_chart(
        category_chart,
        use_container_width=True
    )

    # --------------------------------------------------
    # 9. Detailed sales table
    # --------------------------------------------------

    st.subheader("Sales Transactions")

    display_columns = [
        column for column in [
            "date",
            "transaction_id",
            "product_id",
            "product_name",
            "category",
            "quantity",
            "unit_price",
            "discount",
            "revenue"
        ]
        if column in filtered_df.columns
    ]

    st.dataframe(
        filtered_df[display_columns],
        use_container_width=True,
        hide_index=True
    )

    # --------------------------------------------------
    # 10. Download report
    # --------------------------------------------------

    csv_data = filtered_df.to_csv(index=False).encode("utf-8")

    st.download_button(
        "Download Sales Analytics CSV",
        data=csv_data,
        file_name="sales_analytics_report.csv",
        mime="text/csv"
    )

except Exception as e:
    st.error(f"Unable to generate sales analytics: {e}")
