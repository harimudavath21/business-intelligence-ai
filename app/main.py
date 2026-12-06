
import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT_DIR))

import pandas as pd
import plotly.express as px
import streamlit as st

from ingestion.csv_upload import process_csv
from ingestion.excel_upload import process_excel

from app.auth_ui import (
    api_request,
    get_authenticated_user,
    render_auth_page,
    require_login,
)


st.set_page_config(
    page_title="Business Intelligence AI",
    page_icon="📊",
    layout="wide",
)


# --------------------------------------------------
# BUSINESS MANAGEMENT
# --------------------------------------------------

def render_business_management():
    """Load and manage businesses belonging to the logged-in owner."""

    token = st.session_state.get("access_token")

    if not token:
        st.error("Authentication token is missing. Please log in again.")
        return None

    try:
        businesses = api_request(
            "/businesses",
            method="GET",
            token=token,
        )

    except (ValueError, ConnectionError) as exc:
        st.sidebar.error(f"Unable to load businesses: {exc}")
        return None

    if not isinstance(businesses, list):
        st.sidebar.error("Unexpected response from the business API.")
        return None

    st.sidebar.divider()
    st.sidebar.subheader("Business Management")

    with st.sidebar.expander(
        "➕ Create New Business",
        expanded=len(businesses) == 0,
    ):
        with st.form("create_business_form"):

            business_name = st.text_input("Business Name")

            industry = st.selectbox(
                "Industry",
                [
                    "Retail",
                    "E-commerce",
                    "Restaurant",
                    "Hotel",
                    "Manufacturing",
                    "Healthcare",
                    "Pharmacy",
                    "Wholesale",
                    "Fashion",
                    "Education",
                    "Transportation",
                    "Other",
                ],
            )

            business_type = st.text_input(
                "Business Type",
                placeholder="Example: Supermarket",
            )

            description = st.text_area("Business Description")

            country = st.text_input("Country", value="India")
            state = st.text_input("State", value="Telangana")
            city = st.text_input("City", value="Hyderabad")
            currency = st.text_input("Currency", value="INR")
            timezone = st.text_input("Timezone", value="Asia/Kolkata")

            submitted = st.form_submit_button(
                "Create Business",
                use_container_width=True,
                type="primary",
            )

        if submitted:

            if not business_name.strip():
                st.sidebar.error("Enter a business name.")

            elif not business_type.strip():
                st.sidebar.error("Enter a business type.")

            elif not country.strip():
                st.sidebar.error("Enter a country.")

            else:
                try:
                    new_business = api_request(
                        "/businesses",
                        method="POST",
                        token=token,
                        data={
                            "business_name": business_name.strip(),
                            "industry": industry,
                            "business_type": business_type.strip(),
                            "description": description.strip() or None,
                            "country": country.strip(),
                            "state": state.strip() or None,
                            "city": city.strip() or None,
                            "currency": currency.strip().upper(),
                            "timezone": timezone.strip(),
                        },
                    )

                    new_id = new_business["id"]

                    st.session_state["selected_business_id"] = new_id
                    st.session_state["business_selector"] = new_id

                    st.sidebar.success("Business created successfully!")
                    st.rerun()

                except (ValueError, ConnectionError) as exc:
                    st.sidebar.error(str(exc))

    # Refresh business list.
    try:
        businesses = api_request(
            "/businesses",
            method="GET",
            token=token,
        )

    except (ValueError, ConnectionError) as exc:
        st.sidebar.error(f"Unable to refresh businesses: {exc}")
        return None

    if not businesses:
        st.sidebar.warning(
            "You have not created a business yet. "
            "Use Create New Business above."
        )
        return None

    business_lookup = {
        business["id"]: business
        for business in businesses
    }

    business_ids = list(business_lookup.keys())

    previous_id = st.session_state.get("selected_business_id")

    if previous_id not in business_ids:
        previous_id = business_ids[0]

    st.session_state["selected_business_id"] = previous_id

    selected_id = st.sidebar.selectbox(
        "Select Your Business",
        options=business_ids,
        index=business_ids.index(previous_id),
        format_func=lambda business_id: business_lookup[
            business_id
        ]["business_name"],
        key="business_selector",
    )

    selected_business = business_lookup[selected_id]

    st.session_state["selected_business_id"] = selected_id
    st.session_state["selected_business"] = selected_business

    st.sidebar.success(
        f"Active Business: {selected_business['business_name']}"
    )

    st.sidebar.caption(
        f"Business ID: {selected_business['id']}"
    )

    return selected_business


# --------------------------------------------------
# SAVE SALES RECORDS TO DATABASE
# --------------------------------------------------

def save_sales_to_database(df, business_id, token):
    """Save validated sales records through the authenticated API."""

    required_columns = [
        "store_id",
        "transaction_id",
        "date",
        "product_id",
        "product_name",
        "category",
        "quantity",
        "unit_price",
        "discount",
        "revenue",
    ]

    missing = set(required_columns) - set(df.columns)

    if missing:
        raise ValueError(
            "Missing columns required for database storage: "
            + ", ".join(sorted(missing))
        )

    records = df[required_columns].copy()

    # Convert pandas values into JSON-compatible Python values.
    records["date"] = pd.to_datetime(
        records["date"]
    ).apply(
        lambda value: value.to_pydatetime().isoformat()
    )

    numeric_columns = [
        "quantity",
        "unit_price",
        "discount",
        "revenue",
    ]

    for column in numeric_columns:
        records[column] = records[column].astype(float)

    records = records.to_dict(orient="records")

    total_inserted = 0
    total_duplicates = 0

    # Upload in batches to avoid sending excessively large requests.
    batch_size = 500

    for start in range(0, len(records), batch_size):

        batch = records[start:start + batch_size]

        response = api_request(
            f"/sales/upload?business_id={business_id}",
            method="POST",
            token=token,
            data=batch,
        )

        total_inserted += response.get("inserted_records", 0)
        total_duplicates += response.get(
            "duplicate_records_skipped", 0
        )

    return {
        "inserted": total_inserted,
        "duplicates": total_duplicates,
        "received": len(records),
    }


# --------------------------------------------------
# LOAD PERMANENT SALES RECORDS
# --------------------------------------------------

def load_saved_sales(business_id, token):
    """Retrieve all saved sales records for the selected business."""

    all_records = []
    limit = 1000
    offset = 0

    while True:

        records = api_request(
            f"/sales?business_id={business_id}"
            f"&limit={limit}&offset={offset}",
            method="GET",
            token=token,
        )

        if not isinstance(records, list):
            raise ValueError("Unexpected sales API response.")

        all_records.extend(records)

        if len(records) < limit:
            break

        offset += limit

    if not all_records:
        return pd.DataFrame()

    df = pd.DataFrame(all_records)

    # Remove database-only fields from the analytics dataset.
    df = df.drop(
        columns=["id", "business_id", "created_at"],
        errors="ignore",
    )

    df["date"] = pd.to_datetime(df["date"])

    return df


# --------------------------------------------------
# MAIN DASHBOARD
# --------------------------------------------------

def main_dashboard():
    """Main application dashboard."""

    require_login()

    st.title("📊 Real-Time Business Intelligence & AI Platform")

    st.caption(
        "Monitor business performance, understand trends "
        "and predict future demand."
    )

    selected_business = render_business_management()

    if selected_business is None:
        st.info(
            "Create a business or select an existing business "
            "to continue."
        )
        return

    business_id = selected_business["id"]
    token = st.session_state.get("access_token")

    st.header(
        f"Welcome to {selected_business['business_name']}"
    )

    st.caption(
        f"{selected_business['industry']} | "
        f"{selected_business['business_type']} | "
        f"{selected_business.get('city') or ''}"
    )

    st.header("Sales Data Management")

    uploaded_file = st.file_uploader(
        "Upload your sales dataset",
        type=["csv", "xlsx"],
        key=f"sales_upload_{business_id}",
    )

    try:

        # ------------------------------------------
        # OPTION 1: UPLOAD NEW SALES DATA
        # ------------------------------------------

        if uploaded_file is not None:

            if uploaded_file.name.lower().endswith(".csv"):
                uploaded_df = process_csv(uploaded_file)

            else:
                uploaded_df = process_excel(uploaded_file)

            if uploaded_df is None or uploaded_df.empty:
                st.warning("The uploaded file contains no sales records.")
                return

            required_columns = {
                "business_id",
                "store_id",
                "transaction_id",
                "date",
                "product_id",
                "product_name",
                "category",
                "quantity",
                "unit_price",
                "discount",
                "revenue",
            }

            missing_columns = required_columns - set(
                uploaded_df.columns
            )

            if missing_columns:
                st.error(
                    "The uploaded dataset is missing columns: "
                    + ", ".join(sorted(missing_columns))
                )
                return

            # The API assigns the selected business ID.
            # The uploaded file's business_id is not trusted.

            with st.spinner("Saving sales records to the database..."):

                upload_result = save_sales_to_database(
                    uploaded_df,
                    business_id,
                    token,
                )

            st.success(
                f"Upload processed. "
                f"{upload_result['inserted']:,} new records saved; "
                f"{upload_result['duplicates']:,} duplicates skipped."
            )

            # Load the complete saved dataset for this business.
            with st.spinner("Loading saved business sales data..."):

                df = load_saved_sales(
                    business_id,
                    token,
                )

            st.session_state["sales_df"] = df.copy()
            st.session_state["sales_business_id"] = business_id

        # ------------------------------------------
        # OPTION 2: LOAD PREVIOUSLY SAVED SALES
        # ------------------------------------------

        else:

            with st.spinner("Loading saved sales data..."):

                df = load_saved_sales(
                    business_id,
                    token,
                )

            if not df.empty:

                st.success(
                    "Loaded permanently saved sales records "
                    "for this business."
                )

            else:

                # Demo data is used only if no saved records exist.
                sample_path = (
                    ROOT_DIR / "data" / "sample" / "retail_sales.csv"
                )

                if not sample_path.exists():
                    st.warning(
                        "No saved sales records or sample dataset found. "
                        "Upload your sales file to continue."
                    )
                    return

                df = pd.read_csv(sample_path)
                df["date"] = pd.to_datetime(df["date"])

                st.info(
                    "No saved sales records exist for this business. "
                    "Displaying sample data for demonstration only."
                )

            st.session_state["sales_df"] = df.copy()
            st.session_state["sales_business_id"] = business_id

        # ------------------------------------------
        # VALIDATE DATA FOR DASHBOARD
        # ------------------------------------------

        if df is None or df.empty:
            st.warning("No sales records are available.")
            return

        required_columns = {
            "revenue",
            "transaction_id",
            "product_id",
            "quantity",
            "date",
        }

        missing_columns = required_columns - set(df.columns)

        if missing_columns:
            st.error(
                "The sales dataset is missing required columns: "
                + ", ".join(sorted(missing_columns))
            )
            return

        df["date"] = pd.to_datetime(df["date"])
        df["revenue"] = pd.to_numeric(df["revenue"])
        df["quantity"] = pd.to_numeric(df["quantity"])

        # ------------------------------------------
        # BUSINESS OVERVIEW
        # ------------------------------------------

        total_revenue = df["revenue"].sum()
        total_orders = df["transaction_id"].nunique()
        total_products = df["product_id"].nunique()
        total_quantity = df["quantity"].sum()

        st.header("Business Overview")

        col1, col2, col3, col4 = st.columns(4)

        currency = selected_business.get("currency", "INR")

        col1.metric(
            "Total Revenue",
            f"{currency} {total_revenue:,.2f}",
        )

        col2.metric("Total Orders", f"{total_orders:,}")
        col3.metric("Total Products", f"{total_products:,}")
        col4.metric("Units Sold", f"{total_quantity:,.0f}")

        # ------------------------------------------
        # DAILY SALES PERFORMANCE
        # ------------------------------------------

        st.header("Daily Sales Performance")

        daily_sales = (
            df.groupby("date", as_index=False)["revenue"]
            .sum()
            .sort_values("date")
        )

        fig = px.line(
            daily_sales,
            x="date",
            y="revenue",
            markers=True,
            title="Daily Revenue Trend",
        )

        fig.update_layout(
            xaxis_title="Date",
            yaxis_title=f"Revenue ({currency})",
        )

        st.plotly_chart(fig, use_container_width=True)

        # ------------------------------------------
        # CATEGORY-WISE REVENUE
        # ------------------------------------------

        st.header("Category-wise Revenue")

        if "category" in df.columns:

            category_sales = (
                df.groupby("category", as_index=False)["revenue"]
                .sum()
                .sort_values("revenue", ascending=False)
            )

            fig2 = px.bar(
                category_sales,
                x="category",
                y="revenue",
                color="category",
                title="Revenue by Product Category",
            )

            st.plotly_chart(fig2, use_container_width=True)

        # ------------------------------------------
        # SALES TRANSACTION DETAILS
        # ------------------------------------------

        st.header("Sales Transaction Details")

        st.dataframe(df, use_container_width=True)

    except Exception as exc:
        st.error(f"Unable to process sales data: {exc}")


# --------------------------------------------------
# AUTHENTICATION
# --------------------------------------------------

user = get_authenticated_user()

if not user:

    login_page = st.navigation(
        [
            st.Page(
                render_auth_page,
                title="Login",
                default=True,
            )
        ],
        position="hidden",
    )

    login_page.run()

else:

    pages = {
        "Main": [
            st.Page(
                main_dashboard,
                title="Main",
                default=True,
                icon="📊",
            ),
            st.Page(
                "app_pages/1_Dashboard.py",
                title="Dashboard",
                icon="📈",
            ),
        ],

        "Business Intelligence": [
            st.Page(
                "app_pages/2_Sales_Analytics.py",
                title="Sales Analytics",
                icon="📈",
            ),
            st.Page(
                "app_pages/3_Sales_Forecasting.py",
                title="Sales Forecasting",
                icon="🔮",
            ),
            st.Page(
                "app_pages/4_Product_Insights.py",
                title="Product Insights",
                icon="🛍️",
            ),
            st.Page(
                "app_pages/5_Inventory_Insights.py",
                title="Inventory Insights",
                icon="📦",
            ),
            st.Page(
                "app_pages/6_Data_Management.py",
                title="Data Management",
                icon="📁",
            ),
            st.Page(
                "app_pages/7_Model_Evaluation.py",
                title="Model Evaluation",
                icon="🧪",
            ),
        ],

        "AI Predictions & Alerts": [
            st.Page(
                "app_pages/8_Product_Demand_Forecast.py",
                title="Product Demand Forecast",
                icon="📊",
            ),
            st.Page(
                "app_pages/9_Inventory_Intelligence.py",
                title="Inventory Intelligence",
                icon="🧠",
            ),
            st.Page(
                "app_pages/10_Smart_Business_Alerts.py",
                title="Smart Business Alerts",
                icon="🚨",
            ),
            st.Page(
                "app_pages/11_Notification_Center.py",
                title="Notification Center",
                icon="🔔",
            ),
        ],
        "Planning & Integrations": [
            st.Page(
                "app_pages/12_Business_Event_Calendar.py",
                title="Business Event Calendar",
                icon="📅",
            ),
            st.Page(
                "app_pages/13_Data_Integrations.py",
                title="Data & Notification Integrations",
                icon="🔌",
            ),
        ],
    }

    navigation = st.navigation(
        pages,
        position="sidebar",
    )

    navigation.run()
