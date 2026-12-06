import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT_DIR))

import pandas as pd
import streamlit as st

from app.auth_ui import api_request, require_login


st.set_page_config(
    page_title="Business Event Calendar",
    page_icon="📅",
    layout="wide",
)

require_login()

business = st.session_state.get("selected_business")
business_id = st.session_state.get("selected_business_id")
token = st.session_state.get("access_token")

if not business or not business_id:
    st.warning("Please select a business from the Main page.")
    st.stop()

st.title("Business Event Calendar")
st.caption("Combine automatic holiday awareness with owner-managed promotions and events.")

with st.expander("Add a business event", expanded=False):
    with st.form("business_event_form"):
        title = st.text_input("Event name")
        event_type = st.selectbox(
            "Event type",
            ["Promotion", "Festival", "Holiday", "Launch", "Seasonal", "General"],
        )
        date_range = st.date_input("Event dates", value=[], format="YYYY-MM-DD")
        impact = st.slider("Expected demand impact (%)", -50, 100, 10)
        description = st.text_area("Description")
        submitted = st.form_submit_button("Save event", type="primary")

    if submitted:
        if not title.strip():
            st.error("Enter an event name.")
        elif not isinstance(date_range, (list, tuple)) or len(date_range) != 2:
            st.error("Select both a start and end date.")
        else:
            try:
                api_request(
                    f"/events?business_id={business_id}",
                    method="POST",
                    token=token,
                    data={
                        "title": title.strip(),
                        "event_type": event_type,
                        "start_date": date_range[0].isoformat(),
                        "end_date": date_range[1].isoformat(),
                        "expected_impact": impact,
                        "description": description.strip() or None,
                    },
                )
                st.success("Event added.")
                st.rerun()
            except (ValueError, ConnectionError) as exc:
                st.error(str(exc))

try:
    events = api_request(
        f"/events?business_id={business_id}",
        method="GET",
        token=token,
    )
except (ValueError, ConnectionError) as exc:
    st.error(str(exc))
    st.stop()

st.subheader("Owner-managed events")
if not events:
    st.info("No owner-managed events have been added.")
else:
    event_df = pd.DataFrame(events)
    st.dataframe(event_df, hide_index=True, width="stretch")
    for event in events:
        if st.button(
            f"Delete {event['title']}",
            key=f"delete_event_{event['id']}",
        ):
            try:
                api_request(
                    f"/events/{event['id']}?business_id={business_id}",
                    method="DELETE",
                    token=token,
                )
                st.rerun()
            except (ValueError, ConnectionError) as exc:
                st.error(str(exc))

st.divider()
st.subheader("Supplier orders")
with st.expander("Record incoming stock", expanded=False):
    with st.form("supplier_order_form"):
        product_id = st.text_input("Product ID")
        quantity = st.number_input("Incoming quantity", min_value=1.0, value=1.0)
        order_date = st.date_input("Order date")
        arrival_date = st.date_input("Expected arrival")
        submitted = st.form_submit_button("Save supplier order", type="primary")

    if submitted:
        if not product_id.strip():
            st.error("Enter a product ID.")
        elif arrival_date < order_date:
            st.error("Expected arrival cannot be before the order date.")
        else:
            try:
                api_request(
                    f"/events/orders?business_id={business_id}",
                    method="POST",
                    token=token,
                    data={
                        "product_id": product_id.strip(),
                        "quantity": quantity,
                        "order_date": order_date.isoformat(),
                        "expected_arrival": arrival_date.isoformat(),
                        "status": "Ordered",
                    },
                )
                st.success("Supplier order saved.")
                st.rerun()
            except (ValueError, ConnectionError) as exc:
                st.error(str(exc))

try:
    supplier_orders = api_request(
        f"/events/orders?business_id={business_id}",
        method="GET",
        token=token,
    )
except (ValueError, ConnectionError) as exc:
    supplier_orders = []
    st.error(str(exc))

if supplier_orders:
    st.dataframe(pd.DataFrame(supplier_orders), hide_index=True, width="stretch")
else:
    st.info("No incoming supplier orders are recorded.")

st.divider()
st.subheader("Automatic event awareness")
st.markdown(
    """
    The forecast engine currently applies static Indian festival dates,
    selected public holiday windows, and calendar-season multipliers.
    Owner-managed events are persisted through the events API and applied
    when generating forecasts.
    """
)
