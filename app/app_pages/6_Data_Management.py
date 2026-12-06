
import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT_DIR))

import pandas as pd
import streamlit as st

from app.auth_ui import require_login, api_request


st.set_page_config(
    page_title="Data Management",
    page_icon="📁",
    layout="wide",
)

require_login()

st.title("📁 Data Management")
st.caption(
    "Manage, inspect, and download your business sales and inventory data."
)

# --------------------------------------------------
# 1. SELECTED BUSINESS
# --------------------------------------------------

business = st.session_state.get("selected_business")
business_id = st.session_state.get("selected_business_id")
token = st.session_state.get("access_token")

if not business or not business_id or not token:
    st.warning("Please select a business from the Main Dashboard.")
    st.stop()

business_name = (
    business.get("business_name")
    or business.get("name")
    or "Selected Business"
    if isinstance(business, dict)
    else str(business)
)

st.subheader("Active Business")

c1, c2 = st.columns(2)
c1.metric("Business", business_name)
c2.metric("Business ID", business_id)

st.divider()

# --------------------------------------------------
# 2. LOAD DATABASE SALES SUMMARY
# --------------------------------------------------

st.subheader("Sales Database")

try:
    summary = api_request(
        f"/sales/summary?business_id={business_id}",
        token=token,
    )

    total_records = summary.get("total_records", 0)
    total_revenue = summary.get("total_revenue", 0)
    total_quantity = summary.get("total_quantity", 0)

    c1, c2, c3 = st.columns(3)

    c1.metric("Saved Transactions / Product Lines", f"{total_records:,}")
    c2.metric("Total Revenue", f"{total_revenue:,.2f}")
    c3.metric("Total Units Sold", f"{total_quantity:,.0f}")

except (ValueError, ConnectionError) as exc:
    st.error(f"Unable to load sales summary: {exc}")
    st.stop()

# --------------------------------------------------
# 3. LOAD SALES RECORDS
# --------------------------------------------------

st.divider()
st.subheader("Saved Sales Records")

try:
    sales_records = api_request(
        f"/sales?business_id={business_id}&limit=1000&offset=0",
        token=token,
    )

    sales_df = pd.DataFrame(sales_records)

    if not sales_df.empty:
        sales_df["date"] = pd.to_datetime(
            sales_df["date"],
            errors="coerce"
        )

        st.success(
            f"Loaded {len(sales_df):,} saved sales records."
        )

        st.dataframe(
            sales_df,
            use_container_width=True,
            hide_index=True,
        )

        st.download_button(
            "Download Sales Records (CSV)",
            data=sales_df.to_csv(index=False).encode("utf-8"),
            file_name="saved_sales_records.csv",
            mime="text/csv",
        )

        if total_records > len(sales_df):
            st.info(
                f"Showing the latest {len(sales_df):,} records "
                f"out of {total_records:,} saved records."
            )

    else:
        st.warning(
            "No saved sales records found. Upload a sales dataset "
            "from the Main Dashboard."
        )

except (ValueError, ConnectionError) as exc:
    st.error(f"Unable to load sales records: {exc}")

# --------------------------------------------------
# 4. INVENTORY DATA
# --------------------------------------------------

st.divider()
st.subheader("Inventory Data")

inventory_df = st.session_state.get("inventory_df")
inventory_business_id = st.session_state.get(
    "inventory_business_id"
)

if (
    inventory_df is not None
    and inventory_business_id == business_id
):
    inventory_df = inventory_df.copy()

    c1, c2 = st.columns(2)
    c1.metric("Products in Inventory File", len(inventory_df))

    if "current_stock" in inventory_df.columns:
        stock_total = pd.to_numeric(
            inventory_df["current_stock"],
            errors="coerce"
        ).fillna(0).sum()

        c2.metric("Total Current Stock", f"{stock_total:,.0f}")

    st.success("Inventory dataset is available in this session.")

    st.dataframe(
        inventory_df,
        use_container_width=True,
        hide_index=True,
    )

    st.download_button(
        "Download Inventory Data (CSV)",
        data=inventory_df.to_csv(index=False).encode("utf-8"),
        file_name="inventory_data.csv",
        mime="text/csv",
    )

else:
    st.warning(
        "No inventory dataset is currently loaded for this business. "
        "Upload it from Inventory Insights."
    )

# --------------------------------------------------
# 5. DATA AVAILABILITY
# --------------------------------------------------

st.divider()
st.subheader("Data Availability")

sales_available = total_records > 0

inventory_available = (
    inventory_df is not None
    and inventory_business_id == business_id
)

c1, c2 = st.columns(2)

with c1:
    st.write("**Sales Dataset**")
    if sales_available:
        st.success("Available in database")
    else:
        st.warning("Not uploaded")

with c2:
    st.write("**Inventory Dataset**")
    if inventory_available:
        st.success("Available in current session")
    else:
        st.warning("Not uploaded")

# --------------------------------------------------
# 6. REFRESH
# --------------------------------------------------

st.divider()

if st.button("🔄 Refresh Data", type="primary"):
    st.rerun()

st.caption(
    "Sales records are retrieved from the FastAPI database. "
    "Inventory uploads currently remain in Streamlit session state "
    "and are not permanently stored."
)
