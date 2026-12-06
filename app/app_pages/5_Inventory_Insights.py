
import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT_DIR))

import pandas as pd
import streamlit as st
import plotly.express as px

from app.auth_ui import require_login, api_request
from ml.inventory import build_inventory_report


st.set_page_config(
    page_title="Inventory Insights",
    page_icon="📦",
    layout="wide",
)

require_login()

st.title("📦 Inventory Insights")
st.caption("Monitor stock, estimate demand, and identify replenishment needs.")

business = st.session_state.get("selected_business")
business_id = st.session_state.get("selected_business_id")
token = st.session_state.get("access_token")

if not business or not business_id:
    st.warning("Please select a business from the Main Dashboard.")
    st.stop()

sales_df = st.session_state.get("sales_df")
sales_business_id = st.session_state.get("sales_business_id")

if sales_df is None or sales_business_id != business_id:
    st.warning("No sales data is available for this business.")
    st.stop()

sales_df = sales_df.copy()

required_sales = [
    "date", "product_id", "product_name", "category", "quantity"
]

missing = [column for column in required_sales if column not in sales_df.columns]

if missing:
    st.error("Sales data is missing: " + ", ".join(missing))
    st.stop()


def load_inventory():
    response = api_request(
        f"/inventory?business_id={business_id}",
        method="GET",
        token=token,
    )

    return pd.DataFrame(response or [])


def save_inventory(dataframe):
    records = []

    for _, row in dataframe.iterrows():
        records.append({
            "product_id": str(row["product_id"]).strip(),
            "product_name": (
                str(row["product_name"]).strip()
                if pd.notna(row.get("product_name"))
                else None
            ),
            "current_stock": float(row["current_stock"]),
        })

    response = api_request(
        f"/inventory/upload?business_id={business_id}",
        method="POST",
        token=token,
        data=records,
    )

    return response


st.subheader("Inventory Data")

try:
    inventory_df = load_inventory()
except Exception as error:
    st.error(f"Unable to load saved inventory: {error}")
    st.stop()

uploaded_file = st.file_uploader(
    "Upload Inventory CSV or Excel",
    type=["csv", "xlsx"],
    key=f"inventory_upload_{business_id}",
)

if uploaded_file is not None:
    try:
        if uploaded_file.name.lower().endswith(".csv"):
            uploaded_df = pd.read_csv(uploaded_file)
        else:
            uploaded_df = pd.read_excel(uploaded_file)

        required_inventory = ["product_id", "current_stock"]
        missing_inventory = [
            column for column in required_inventory
            if column not in uploaded_df.columns
        ]

        if missing_inventory:
            st.error(
                "Inventory file is missing: "
                + ", ".join(missing_inventory)
            )
            st.stop()

        if "product_name" not in uploaded_df.columns:
            uploaded_df["product_name"] = None

        uploaded_df = uploaded_df[
            ["product_id", "product_name", "current_stock"]
        ].copy()

        uploaded_df["product_id"] = (
            uploaded_df["product_id"].astype(str).str.strip()
        )

        uploaded_df["current_stock"] = pd.to_numeric(
            uploaded_df["current_stock"], errors="coerce"
        )

        if uploaded_df["product_id"].eq("").any():
            st.error("Product IDs cannot be empty.")
            st.stop()

        if uploaded_df["product_id"].duplicated().any():
            st.error("Your file contains duplicate product IDs.")
            st.stop()

        if uploaded_df["current_stock"].isna().any():
            st.error("Stock quantities must be valid numbers.")
            st.stop()

        if (uploaded_df["current_stock"] < 0).any():
            st.error("Stock quantities cannot be negative.")
            st.stop()

        if st.button("Save Inventory Permanently", type="primary"):
            result = save_inventory(uploaded_df)

            st.success(
                f"Saved {result.get('total_received', len(uploaded_df))} "
                "inventory records permanently."
            )

            st.rerun()

    except Exception as error:
        st.error(f"Unable to process inventory file: {error}")

if inventory_df.empty:
    st.warning("No saved inventory found. Upload an inventory file.")

    sample = pd.DataFrame({
        "product_id": ["P001", "P002", "P003"],
        "product_name": ["Milk", "Rice", "Bread"],
        "current_stock": [20, 100, 15],
    })

    st.download_button(
        "Download Sample Inventory Template",
        data=sample.to_csv(index=False).encode("utf-8"),
        file_name="inventory_template.csv",
        mime="text/csv",
    )
    st.stop()

inventory_df = inventory_df[
    ["product_id", "product_name", "current_stock"]
].copy()

st.success(f"{len(inventory_df)} inventory products loaded from the database.")

st.subheader("Replenishment Settings")

col1, col2, col3 = st.columns(3)

with col1:
    forecast_days = st.number_input(
        "Demand forecast period (days)", 1, 90, 7
    )

with col2:
    lead_time_days = st.number_input(
        "Supplier lead time (days)", 0, 90, 3
    )

with col3:
    safety_stock_days = st.number_input(
        "Safety stock coverage (days)", 0, 90, 2
    )

try:
    report = build_inventory_report(
        sales_df=sales_df,
        inventory_df=inventory_df,
        forecast_days=int(forecast_days),
        lead_time_days=int(lead_time_days),
        safety_stock_days=int(safety_stock_days),
        incoming_orders=pd.DataFrame(
            api_request(
                f"/events/orders?business_id={business_id}",
                method="GET",
                token=token,
            ) or []
        ),
    )
except Exception as error:
    st.error(f"Unable to generate inventory report: {error}")
    st.stop()

st.session_state["inventory_report"] = report.copy()
st.session_state["inventory_report_business_id"] = business_id

st.subheader("Inventory Overview")

total_products = len(report)
out_of_stock = int((report["stock_status"] == "Out of stock").sum())
urgent = int((report["stock_status"] == "Reorder urgently").sum())
low_stock = int((report["stock_status"] == "Low stock").sum())
total_reorder = int(report["recommended_reorder_quantity"].sum())

c1, c2, c3, c4, c5 = st.columns(5)

c1.metric("Products Tracked", total_products)
c2.metric("Out of Stock", out_of_stock)
c3.metric("Urgent Reorders", urgent)
c4.metric("Low Stock", low_stock)
c5.metric("Units to Reorder", total_reorder)

st.divider()

st.subheader("Stock Status Distribution")

status_counts = report["stock_status"].value_counts().reset_index()
status_counts.columns = ["stock_status", "products"]

st.plotly_chart(
    px.bar(
        status_counts,
        x="stock_status",
        y="products",
        color="stock_status",
        title="Products by Stock Status",
    ),
    use_container_width=True,
)

st.subheader("Current Stock vs Average Daily Demand")

st.plotly_chart(
    px.bar(
        report,
        x="product_name",
        y=["current_stock", "average_daily_demand"],
        barmode="group",
        title="Stock and Daily Demand Comparison",
    ),
    use_container_width=True,
)

st.subheader("Replenishment Recommendations")

reorder_report = report[
    report["recommended_reorder_quantity"] > 0
].copy()

if reorder_report.empty:
    st.success("No replenishment is currently recommended.")
else:
    st.warning(f"{len(reorder_report)} products require replenishment.")

    reorder_columns = [
        "product_id",
        "product_name",
        "current_stock",
        "average_daily_demand",
        "days_of_stock_remaining",
        "expected_demand_during_lead_time",
        "safety_stock_units",
        "recommended_reorder_quantity",
        "stock_status",
    ]

    st.dataframe(
        reorder_report[reorder_columns],
        use_container_width=True,
        hide_index=True,
    )

st.subheader("Complete Inventory Report")

st.dataframe(report, use_container_width=True, hide_index=True)

st.download_button(
    "Download Inventory Report",
    data=report.to_csv(index=False).encode("utf-8"),
    file_name="inventory_insights_report.csv",
    mime="text/csv",
)

st.caption(
    "Demand estimates use the latest seven calendar days of sales. "
    "Reorder quantities are rule-based estimates, not trained ML predictions."
)
