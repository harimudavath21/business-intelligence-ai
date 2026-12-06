import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT_DIR))

import pandas as pd
import streamlit as st

from app.auth_ui import require_login

from ml.inventory import build_inventory_report


st.set_page_config(
    page_title="Inventory Intelligence",
    page_icon="📦",
    layout="wide",
)

require_login()

st.title("📦 Inventory Intelligence")
st.caption(
    "Monitor stock levels and estimate replenishment needs from recent sales."
)

# Validate the selected business.
selected_business = st.session_state.get("selected_business")
business_id = st.session_state.get("selected_business_id")

if not selected_business or not business_id:
    st.warning("Please select a business from the Main page first.")
    st.stop()

# Load sales data belonging to this business only.
sales_df = st.session_state.get("sales_df")
sales_business_id = st.session_state.get("sales_business_id")

if sales_df is None or sales_df.empty:
    st.warning("Upload sales data for this business first.")
    st.stop()

if sales_business_id != business_id:
    st.warning("The sales data does not belong to the selected business.")
    st.stop()

sales_df = sales_df.copy()

required_sales = {
    "date", "product_id", "product_name", "category", "quantity"
}
missing = required_sales - set(sales_df.columns)

if missing:
    st.error(
        "Your sales dataset is missing required columns: "
        + ", ".join(sorted(missing))
    )
    st.stop()

# One row per product, based on the sales catalog.
catalog = (
    sales_df.sort_values("date")
    .groupby("product_id", as_index=False)
    .agg(
        product_name=("product_name", "last"),
        category=("category", "last"),
    )
)

st.subheader("1. Provide current inventory")

input_method = st.radio(
    "How would you like to enter stock quantities?",
    ["Enter manually", "Upload inventory CSV"],
    horizontal=True,
)

inventory_df = None

if input_method == "Enter manually":
    manual_template = catalog[["product_id", "product_name"]].copy()
    manual_template["current_stock"] = 0

    st.write(
        "Edit the Current Stock column for each product. "
        "Enter the number of units physically available."
    )

    edited_inventory = st.data_editor(
        manual_template,
        use_container_width=True,
        hide_index=True,
        num_rows="fixed",
        disabled=["product_id", "product_name"],
        column_config={
            "current_stock": st.column_config.NumberColumn(
                "Current Stock",
                min_value=0,
                step=1,
                format="%d",
            )
        },
    )

    inventory_df = edited_inventory[["product_id", "current_stock"]].copy()

else:
    st.write(
        "Upload a CSV with one row per product and these columns: "
        "`product_id`, `current_stock`. You may also include `product_name`."
    )

    template = catalog[["product_id", "product_name"]].copy()
    template["current_stock"] = 0

    st.download_button(
        "Download inventory CSV template",
        data=template.to_csv(index=False).encode("utf-8"),
        file_name="inventory_template.csv",
        mime="text/csv",
    )

    uploaded_inventory = st.file_uploader(
        "Upload inventory CSV",
        type=["csv"],
        key="inventory_csv",
    )

    if uploaded_inventory is not None:
        try:
            inventory_df = pd.read_csv(uploaded_inventory)
        except Exception as exc:
            st.error(f"Could not read inventory CSV: {exc}")

st.divider()
st.subheader("2. Replenishment settings")

col1, col2, col3 = st.columns(3)

with col1:
    forecast_days = st.selectbox(
        "Demand outlook (days)",
        [7, 14, 30],
        index=0,
    )

with col2:
    lead_time_days = st.number_input(
        "Supplier lead time (days)",
        min_value=0,
        max_value=90,
        value=3,
        step=1,
    )

with col3:
    safety_stock_days = st.number_input(
        "Safety stock (days of demand)",
        min_value=0,
        max_value=90,
        value=2,
        step=1,
    )

if st.button("Analyze Inventory", type="primary"):
    if inventory_df is None:
        st.warning("Enter stock quantities or upload an inventory CSV first.")
    else:
        try:
            report = build_inventory_report(
                sales_df=sales_df,
                inventory_df=inventory_df,
                forecast_days=forecast_days,
                lead_time_days=int(lead_time_days),
                safety_stock_days=int(safety_stock_days),
            )
            st.session_state["inventory_report"] = report
            st.session_state["inventory_report_business_id"] = business_id
            st.session_state["inventory_settings"] = {
                "forecast_days": forecast_days,
                "lead_time_days": int(lead_time_days),
                "safety_stock_days": int(safety_stock_days),
            }
            st.success("Inventory analysis completed.")
        except Exception as exc:
            st.error(f"Inventory analysis error: {exc}")

# Display the most recently generated report.
if (
    "inventory_report" in st.session_state
    and st.session_state.get("inventory_report_business_id") == business_id
):
    report = st.session_state["inventory_report"].copy()

    st.divider()
    st.subheader("3. Inventory results")

    urgent_count = report["stock_status"].isin(
        ["Out of stock", "Reorder urgently"]
    ).sum()
    low_count = (report["stock_status"] == "Low stock").sum()
    reorder_units = report["recommended_reorder_quantity"].sum()

    metric1, metric2, metric3 = st.columns(3)
    metric1.metric("Products analyzed", len(report))
    metric2.metric("Urgent / out of stock", int(urgent_count))
    metric3.metric("Total suggested reorder units", int(reorder_units))

    st.subheader("Stock alerts")

    alerts = report[
        report["stock_status"].isin(
            ["Out of stock", "Reorder urgently", "Low stock"]
        )
    ]

    if alerts.empty:
        st.success("No low-stock alerts based on the selected assumptions.")
    else:
        st.dataframe(
            alerts[
                [
                    "product_id",
                    "product_name",
                    "current_stock",
                    "average_daily_demand",
                    "days_of_stock_remaining",
                    "recommended_reorder_quantity",
                    "stock_status",
                ]
            ].rename(
                columns={
                    "product_id": "Product ID",
                    "product_name": "Product",
                    "current_stock": "Current Stock",
                    "average_daily_demand": "Average Daily Demand",
                    "days_of_stock_remaining": "Days of Stock Left",
                    "recommended_reorder_quantity": "Suggested Reorder",
                    "stock_status": "Status",
                }
            ),
            use_container_width=True,
            hide_index=True,
        )

    st.subheader("Complete inventory report")

    display_report = report.rename(
        columns={
            "product_id": "Product ID",
            "product_name": "Product",
            "category": "Category",
            "units_sold_last_7_days": "Units Sold (Last 7 Days)",
            "average_daily_demand": "Average Daily Demand",
            "current_stock": "Current Stock",
            "days_of_stock_remaining": "Days of Stock Left",
            "expected_demand_during_lead_time": "Lead-Time Demand",
            "safety_stock_units": "Safety Stock Units",
            "recommended_reorder_quantity": "Suggested Reorder",
            "estimated_demand_next_period": "Estimated Demand",
            "stock_status": "Status",
        }
    )

    st.dataframe(
        display_report,
        use_container_width=True,
        hide_index=True,
    )

    csv_data = report.to_csv(index=False).encode("utf-8")
    st.download_button(
        "Download inventory report",
        data=csv_data,
        file_name="inventory_report.csv",
        mime="text/csv",
    )

    st.caption(
        "Estimates use the latest 7 calendar days of recorded sales. "
        "They assume sales records are complete and products were available "
        "for sale. Adjust lead time and safety-stock settings to match your "
        "supplier and business requirements. This is a decision-support "
        "estimate, not an automatic purchase order."
    )
