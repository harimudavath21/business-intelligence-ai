
import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT_DIR))

import pandas as pd
import streamlit as st

from app.auth_ui import api_request, require_login
from ml.business_alerts import build_business_alerts


st.set_page_config(
    page_title="Smart Business Alerts",
    page_icon="🔔",
    layout="wide",
)

require_login()

st.title("Smart Business Alerts & Notifications")
st.caption(
    "Monitor business performance, detect unusual changes "
    "and identify inventory risks."
)


# ==========================================
# 1. VERIFY SELECTED BUSINESS
# ==========================================

selected_business = st.session_state.get("selected_business")
business_id = st.session_state.get("selected_business_id")

if not selected_business or not business_id:
    st.warning("Please select a business from the Main page first.")
    st.stop()

business_name = selected_business.get(
    "business_name",
    "Selected Business",
)

st.subheader(f"Business: {business_name}")


# ==========================================
# 2. LOAD SALES DATA
# ==========================================

sales_df = st.session_state.get("sales_df")
sales_business_id = st.session_state.get("sales_business_id")

if sales_df is None or sales_df.empty:
    st.warning("No sales data available. Upload sales data first.")
    st.stop()

if sales_business_id != business_id:
    st.warning(
        "The current sales data does not belong to the selected "
        "business. Select the correct business and upload its sales data."
    )
    st.stop()


# ==========================================
# 3. LOAD INVENTORY REPORT
# ==========================================

inventory_report = None

inventory_business_id = st.session_state.get(
    "inventory_report_business_id"
)

if inventory_business_id == business_id:
    inventory_report = st.session_state.get("inventory_report")


# ==========================================
# 4. CREATE DATA SIGNATURE
# ==========================================

sales_signature = int(
    pd.util.hash_pandas_object(
        sales_df,
        index=True,
    ).sum()
)

inventory_signature = None

if inventory_report is not None:
    inventory_signature = int(
        pd.util.hash_pandas_object(
            inventory_report,
            index=True,
        ).sum()
    )

current_signature = (
    business_id,
    sales_signature,
    inventory_signature,
)

refresh = st.button(
    "Refresh Alerts",
    type="primary",
)


# ==========================================
# 5. GENERATE ALERTS
# ==========================================

if (
    st.session_state.get("business_alerts_signature")
    != current_signature
    or refresh
):
    try:
        st.session_state["business_alerts"] = build_business_alerts(
            sales_df=sales_df,
            inventory_report=inventory_report,
        )

        st.session_state["business_alerts_signature"] = (
            current_signature
        )

    except Exception as exc:
        st.error(f"Could not generate alerts: {exc}")
        st.stop()

alerts = st.session_state["business_alerts"].copy()


# ==========================================
# 6. SAVE ALERTS WITHOUT DUPLICATES
# ==========================================

token = st.session_state.get("access_token")

# Version change forces one synchronization with the
# database using the new duplicate-prevention logic.
notification_signature = (
    "dedupe-v2",
    business_id,
    current_signature,
)

if (
    st.session_state.get("notification_sync_signature")
    != notification_signature
):

    if not token:
        st.error("Authentication expired. Please log in again.")
        st.stop()

    # --------------------------------------
    # Fetch existing notifications
    # --------------------------------------

    existing_keys = set()
    offset = 0
    limit = 100

    try:
        while True:

            existing_notifications = api_request(
                (
                    f"/notifications?business_id={business_id}"
                    f"&limit={limit}&offset={offset}"
                ),
                method="GET",
                token=token,
            )

            if not isinstance(existing_notifications, list):
                raise ValueError(
                    "Unexpected response while loading notifications."
                )

            for notification in existing_notifications:

                key = (
                    str(notification.get("title", "")),
                    str(notification.get("message", "")),
                    str(notification.get("category", "")),
                    str(notification.get("severity", "")),
                )

                existing_keys.add(key)

            if len(existing_notifications) < limit:
                break

            offset += limit

    except (ValueError, ConnectionError) as exc:
        st.error(
            f"Could not check existing notifications: {exc}"
        )
        st.stop()

    # --------------------------------------
    # Save only new alerts
    # --------------------------------------

    saved_count = 0
    skipped_count = 0
    failed_count = 0

    for _, alert in alerts.iterrows():

        category = (
            "Inventory"
            if alert["category"] == "Inventory"
            else "Sales"
        )

        severity = (
            "Information"
            if alert["severity"] == "Info"
            else alert["severity"]
        )

        message = str(alert["message"])

        if pd.notna(alert["date"]) and str(alert["date"]).strip():
            message += f" Date: {alert['date']}"

        title = str(alert["title"])

        # Create a unique comparison key.
        alert_key = (
            title,
            message,
            category,
            severity,
        )

        # Skip alerts that already exist.
        if alert_key in existing_keys:
            skipped_count += 1
            continue

        try:
            api_request(
                "/notifications",
                method="POST",
                data={
                    "title": title,
                    "message": message,
                    "category": category,
                    "severity": severity,
                    "business_id": business_id,
                },
                token=token,
            )

            saved_count += 1

            # Prevent duplicates within this same alert batch.
            existing_keys.add(alert_key)

        except (ValueError, ConnectionError) as exc:
            failed_count += 1

            st.warning(
                f"Could not save notification "
                f"'{title}': {exc}"
            )

    # Mark synchronization complete only if all saves succeeded.
    if failed_count == 0:
        st.session_state["notification_sync_signature"] = (
            notification_signature
        )

    if saved_count:
        st.success(
            f"{saved_count} new notifications saved."
        )

    if skipped_count:
        st.info(
            f"{skipped_count} duplicate notifications skipped."
        )

    if failed_count:
        st.warning(
            f"{failed_count} notifications could not be saved. "
            "They will be retried on the next page run."
        )


# ==========================================
# 7. ALERT OVERVIEW
# ==========================================

st.subheader("Alert Overview")

critical_count = (alerts["severity"] == "Critical").sum()
high_count = (alerts["severity"] == "High").sum()
medium_count = (alerts["severity"] == "Medium").sum()
info_count = (alerts["severity"] == "Info").sum()

col1, col2, col3, col4 = st.columns(4)

col1.metric("Critical Alerts", int(critical_count))
col2.metric("High Alerts", int(high_count))
col3.metric("Medium Alerts", int(medium_count))
col4.metric("Information", int(info_count))

st.divider()


# ==========================================
# 8. FILTER ALERTS
# ==========================================

st.subheader("Business Notifications")

category_options = ["All"] + sorted(
    alerts["category"].dropna().unique().tolist()
)

selected_category = st.selectbox(
    "Filter by alert category",
    category_options,
)

severity_options = [
    "All",
    "Critical",
    "High",
    "Medium",
    "Info",
]

selected_severity = st.selectbox(
    "Filter by severity",
    severity_options,
)

filtered_alerts = alerts.copy()

if selected_category != "All":
    filtered_alerts = filtered_alerts[
        filtered_alerts["category"] == selected_category
    ]

if selected_severity != "All":
    filtered_alerts = filtered_alerts[
        filtered_alerts["severity"] == selected_severity
    ]


# ==========================================
# 9. DISPLAY ALERT CARDS
# ==========================================

if filtered_alerts.empty:

    st.success("No alerts match the selected filters.")

else:

    for _, alert in filtered_alerts.iterrows():

        severity = alert["severity"]

        if severity == "Critical":
            st.error(
                f"CRITICAL: {alert['title']}\n\n"
                f"{alert['message']}"
            )

        elif severity == "High":
            st.warning(
                f"HIGH: {alert['title']}\n\n"
                f"{alert['message']}"
            )

        elif severity == "Medium":
            st.info(
                f"MEDIUM: {alert['title']}\n\n"
                f"{alert['message']}"
            )

        else:
            st.caption(
                f"INFO: {alert['title']}\n\n"
                f"{alert['message']}"
            )

        if pd.notna(alert["date"]) and str(alert["date"]).strip():
            st.caption(f"Date: {alert['date']}")

        st.divider()


# ==========================================
# 10. COMPLETE ALERT REPORT
# ==========================================

st.subheader("Complete Alert Report")

display_alerts = alerts.rename(
    columns={
        "category": "Category",
        "severity": "Severity",
        "title": "Alert",
        "message": "Details",
        "date": "Date",
    }
)

st.dataframe(
    display_alerts,
    use_container_width=True,
    hide_index=True,
)


# ==========================================
# 11. DOWNLOAD REPORT
# ==========================================

csv_data = alerts.to_csv(index=False).encode("utf-8")

st.download_button(
    "Download Alert Report",
    data=csv_data,
    file_name="business_alerts.csv",
    mime="text/csv",
)


# ==========================================
# 12. GUIDANCE
# ==========================================

st.divider()

st.subheader("How to get better alerts")

st.markdown(
    """
    - Use at least 14 days of sales history for weekday-based
      sales opportunity detection.
    - Use at least 8 days of sales history for anomaly detection.
    - Run Inventory Intelligence to include inventory alerts.
    - Refresh alerts after uploading new business data.
    """
)

st.caption(
    "These alerts are rule-based decision-support estimates. "
    "They do not automatically place orders or guarantee future sales."
)
