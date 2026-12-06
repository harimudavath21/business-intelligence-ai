
import sys
from pathlib import Path
from urllib.parse import urlencode

ROOT_DIR = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT_DIR))

import streamlit as st

from app.auth_ui import api_request, require_login


st.set_page_config(
    page_title="Notification Center",
    page_icon="🔔",
    layout="wide",
)

require_login()

st.title("🔔 Notification Center")
st.caption(
    "View, filter and manage your business notifications."
)


# ==========================================
# BUSINESS AND AUTHENTICATION
# ==========================================

token = st.session_state.get("access_token")
selected_business = st.session_state.get("selected_business")
business_id = st.session_state.get("selected_business_id")

if not token:
    st.error("Please log in again.")
    st.stop()

if not selected_business or not business_id:
    st.warning(
        "Please visit the Main page and select a business first."
    )
    st.stop()

business_name = selected_business.get(
    "business_name",
    "Selected Business",
)

st.subheader(f"Business: {business_name}")


# ==========================================
# UNREAD NOTIFICATION COUNT
# ==========================================

try:
    unread_result = api_request(
        f"/notifications/unread-count?business_id={business_id}",
        method="GET",
        token=token,
    )

    unread_count = unread_result.get("unread_count", 0)

except (ValueError, ConnectionError) as exc:
    st.error(f"Unable to load unread count: {exc}")
    st.stop()


# ==========================================
# NOTIFICATION SUMMARY
# ==========================================

col1, col2 = st.columns(2)

col1.metric(
    "Unread Notifications",
    unread_count,
)

col2.metric(
    "Active Business",
    business_name,
)


st.divider()


# ==========================================
# FILTERS
# ==========================================

st.subheader("Filter Notifications")

col1, col2, col3 = st.columns(3)

with col1:
    category = st.selectbox(
        "Category",
        [
            "All",
            "Sales",
            "Inventory",
            "Forecasting",
            "General",
        ],
        key="notification_category_filter",
    )

with col2:
    severity = st.selectbox(
        "Severity",
        [
            "All",
            "Critical",
            "High",
            "Medium",
            "Information",
        ],
        key="notification_severity_filter",
    )

with col3:
    unread_only = st.checkbox(
        "Show unread only",
        key="notification_unread_filter",
    )


# ==========================================
# PAGINATION SETTINGS
# ==========================================

limit = 20

if "notification_offset" not in st.session_state:
    st.session_state["notification_offset"] = 0

if st.button("Apply Filters"):
    st.session_state["notification_offset"] = 0
    st.rerun()


# ==========================================
# LOAD NOTIFICATIONS
# ==========================================

params = {
    "business_id": business_id,
    "limit": limit,
    "offset": st.session_state["notification_offset"],
}

if category != "All":
    params["category"] = category

if severity != "All":
    params["severity"] = severity

if unread_only:
    params["unread_only"] = "true"

endpoint = "/notifications?" + urlencode(params)

try:
    notifications = api_request(
        endpoint,
        method="GET",
        token=token,
    )

except (ValueError, ConnectionError) as exc:
    st.error(f"Unable to load notifications: {exc}")
    st.stop()


# ==========================================
# MARK ALL AS READ
# ==========================================

if notifications and any(
    not notification["is_read"]
    for notification in notifications
):
    if st.button(
        "Mark All Notifications as Read",
        type="primary",
    ):
        try:
            api_request(
                f"/notifications/read-all?business_id={business_id}",
                method="PATCH",
                token=token,
            )

            st.success("All notifications marked as read.")
            st.rerun()

        except (ValueError, ConnectionError) as exc:
            st.error(str(exc))


st.divider()


# ==========================================
# DISPLAY NOTIFICATIONS
# ==========================================

st.subheader("Notification History")

if not notifications:

    st.info("No notifications found for the selected filters.")

else:

    for notification in notifications:

        with st.container(border=True):

            col1, col2 = st.columns([5, 1])

            with col1:

                st.markdown(
                    f"**{notification['title']}**"
                )

                st.write(notification["message"])

                st.caption(
                    f"Category: {notification['category']} | "
                    f"Severity: {notification['severity']}"
                )

                st.caption(
                    f"Created: {notification['created_at']}"
                )

            with col2:

                if notification["is_read"]:
                    st.success("Read")

                else:
                    st.warning("Unread")

                    if st.button(
                        "Mark Read",
                        key=f"read_notification_{notification['id']}",
                        use_container_width=True,
                    ):

                        try:
                            api_request(
                                f"/notifications/{notification['id']}/read",
                                method="PATCH",
                                token=token,
                            )

                            st.rerun()

                        except (ValueError, ConnectionError) as exc:
                            st.error(str(exc))


# ==========================================
# PAGINATION
# ==========================================

st.divider()

previous_col, page_col, next_col = st.columns([1, 2, 1])

with previous_col:

    if st.button(
        "Previous",
        disabled=st.session_state["notification_offset"] == 0,
        use_container_width=True,
    ):
        st.session_state["notification_offset"] = max(
            0,
            st.session_state["notification_offset"] - limit,
        )
        st.rerun()

with page_col:

    page_number = (
        st.session_state["notification_offset"] // limit
    ) + 1

    st.write(
        f"Page {page_number} · "
        f"{len(notifications)} notifications displayed"
    )

with next_col:

    if st.button(
        "Next",
        disabled=len(notifications) < limit,
        use_container_width=True,
    ):
        st.session_state["notification_offset"] += limit
        st.rerun()
