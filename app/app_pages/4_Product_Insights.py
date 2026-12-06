
import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT_DIR))

import streamlit as st
import pandas as pd
import plotly.express as px

from app.auth_ui import require_login


st.set_page_config(
    page_title="Product Insights",
    page_icon="🛍️",
    layout="wide"
)

require_login()

st.title("🛍️ Product Insights")
st.caption("Understand product performance, demand, and revenue contribution.")

# --------------------------------------------------
# 1. Validate business and sales data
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
        "Upload sales data from the Main Dashboard."
    )
    st.stop()

df = df.copy()

if df.empty:
    st.warning("The sales dataset is empty.")
    st.stop()

# --------------------------------------------------
# 2. Validate and prepare columns
# --------------------------------------------------

required_columns = [
    "product_name",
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

df["product_name"] = df["product_name"].fillna("Unknown")
df["quantity"] = pd.to_numeric(df["quantity"], errors="coerce")
df["revenue"] = pd.to_numeric(df["revenue"], errors="coerce")

df = df.dropna(subset=["quantity", "revenue"])

if df.empty:
    st.error("No valid product sales records found.")
    st.stop()

if "category" not in df.columns:
    df["category"] = "Uncategorized"

df["category"] = df["category"].fillna("Uncategorized")

currency = selected_business.get("currency", "INR")

if currency.upper() == "INR":
    currency_symbol = "\u20B9"
else:
    currency_symbol = currency + " "

# --------------------------------------------------
# 3. Date filtering
# --------------------------------------------------

st.subheader("Product Analysis Filters")

if "date" in df.columns:
    df["date"] = pd.to_datetime(df["date"], errors="coerce")
    df = df.dropna(subset=["date"])

    if df.empty:
        st.warning("No valid transaction dates found.")
        st.stop()

    col1, col2 = st.columns(2)

    with col1:
        start_date = st.date_input(
            "Start date",
            value=df["date"].min().date(),
            min_value=df["date"].min().date(),
            max_value=df["date"].max().date(),
            key="product_start_date"
        )

    with col2:
        end_date = st.date_input(
            "End date",
            value=df["date"].max().date(),
            min_value=df["date"].min().date(),
            max_value=df["date"].max().date(),
            key="product_end_date"
        )

    if start_date > end_date:
        st.error("Start date cannot be after end date.")
        st.stop()

    df = df[
        (df["date"].dt.date >= start_date)
        & (df["date"].dt.date <= end_date)
    ].copy()

    if df.empty:
        st.warning("No product sales found for this date range.")
        st.stop()

# --------------------------------------------------
# 4. Product aggregation
# --------------------------------------------------

product_summary = (
    df.groupby("product_name", as_index=False)
    .agg(
        total_revenue=("revenue", "sum"),
        total_quantity=("quantity", "sum"),
        transaction_count=("product_name", "size")
    )
    .sort_values("total_revenue", ascending=False)
)

category_summary = (
    df.groupby("category", as_index=False)
    .agg(
        total_revenue=("revenue", "sum"),
        total_quantity=("quantity", "sum")
    )
    .sort_values("total_revenue", ascending=False)
)

total_revenue = df["revenue"].sum()
total_quantity = df["quantity"].sum()
total_products = df["product_name"].nunique()

if "transaction_id" in df.columns:
    total_transactions = df["transaction_id"].nunique()
else:
    total_transactions = len(df)

# --------------------------------------------------
# 5. Product KPIs
# --------------------------------------------------

st.subheader("Product Performance Overview")

c1, c2, c3, c4 = st.columns(4)

c1.metric(
    "Product Revenue",
    f"{currency_symbol}{total_revenue:,.2f}"
)

c2.metric("Products", f"{total_products:,}")

c3.metric("Units Sold", f"{total_quantity:,.0f}")

c4.metric("Transactions", f"{total_transactions:,}")

st.divider()

# --------------------------------------------------
# 6. Best-selling products
# --------------------------------------------------

st.subheader("🏆 Top Performing Products")

top_products = product_summary.head(10)

left, right = st.columns(2)

with left:
    revenue_chart = px.bar(
        top_products.sort_values("total_revenue"),
        x="total_revenue",
        y="product_name",
        orientation="h",
        title="Top Products by Revenue",
        labels={
            "total_revenue": f"Revenue ({currency_symbol})",
            "product_name": "Product"
        }
    )

    st.plotly_chart(
        revenue_chart,
        use_container_width=True
    )

with right:
    quantity_chart = px.bar(
        top_products.sort_values("total_quantity"),
        x="total_quantity",
        y="product_name",
        orientation="h",
        title="Top Products by Units Sold",
        labels={
            "total_quantity": "Units Sold",
            "product_name": "Product"
        }
    )

    st.plotly_chart(
        quantity_chart,
        use_container_width=True
    )

# --------------------------------------------------
# 7. Category contribution
# --------------------------------------------------

st.subheader("Category Performance")

left, right = st.columns(2)

with left:
    category_chart = px.pie(
        category_summary,
        names="category",
        values="total_revenue",
        hole=0.4,
        title="Revenue Contribution by Category"
    )

    st.plotly_chart(
        category_chart,
        use_container_width=True
    )

with right:
    category_bar = px.bar(
        category_summary,
        x="category",
        y="total_quantity",
        color="category",
        title="Units Sold by Category",
        labels={
            "category": "Category",
            "total_quantity": "Units Sold"
        }
    )

    st.plotly_chart(
        category_bar,
        use_container_width=True
    )

# --------------------------------------------------
# 8. Product ranking
# --------------------------------------------------

st.subheader("Product Rankings")

ranking = product_summary.copy()

ranking.insert(
    0,
    "rank",
    range(1, len(ranking) + 1)
)

ranking["revenue_share_percent"] = (
    ranking["total_revenue"] / total_revenue * 100
    if total_revenue != 0 else 0
)

st.dataframe(
    ranking.rename(columns={
        "rank": "Rank",
        "product_name": "Product",
        "total_revenue": "Revenue",
        "total_quantity": "Units Sold",
        "transaction_count": "Sales Records",
        "revenue_share_percent": "Revenue Share (%)"
    }).style.format({
        "Revenue": f"{currency_symbol}{{:,.2f}}",
        "Revenue Share (%)": "{:.2f}%"
    }),
    use_container_width=True,
    hide_index=True
)

# --------------------------------------------------
# 9. Low-performing products
# --------------------------------------------------

st.subheader("Products Requiring Attention")

if len(product_summary) > 1:
    bottom_products = (
        product_summary
        .sort_values("total_revenue")
        .head(min(5, len(product_summary)))
    )

    st.dataframe(
        bottom_products.rename(columns={
            "product_name": "Product",
            "total_revenue": "Revenue",
            "total_quantity": "Units Sold",
            "transaction_count": "Sales Records"
        }).style.format({
            "Revenue": f"{currency_symbol}{{:,.2f}}"
        }),
        use_container_width=True,
        hide_index=True
    )

    st.caption(
        "These products have the lowest revenue in the selected period. "
        "Low revenue alone does not prove poor profitability or weak demand."
    )
else:
    st.info("More than one product is needed for a product comparison.")

# --------------------------------------------------
# 10. Download product report
# --------------------------------------------------

st.subheader("Download Product Report")

report = product_summary.to_csv(index=False).encode("utf-8")

st.download_button(
    "Download Product Insights CSV",
    data=report,
    file_name="product_insights_report.csv",
    mime="text/csv"
)
