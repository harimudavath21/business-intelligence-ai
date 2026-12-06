import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT_DIR))

import pandas as pd
import streamlit as st

from app.auth_ui import api_request, require_login
from ml.data_integrations import load_api_data, load_database_query
from ml.notification_channels import (
    send_email,
    send_sms,
    send_whatsapp,
    sms_provider_status,
    whatsapp_provider_status,
)


st.set_page_config(
    page_title="Integrations",
    page_icon="🔌",
    layout="wide",
)

require_login()

business_id = st.session_state.get("selected_business_id")
token = st.session_state.get("access_token")

st.title("External Integrations")
st.caption("Import external records and configure outbound notification providers.")

tab1, tab2, tab3 = st.tabs(
    ["Data imports", "Notification test", "Stock notification settings"]
)

with tab1:
    source = st.segmented_control(
        "Source",
        options=["External API", "SQL database"],
        selection_mode="single",
    )

    if source == "External API":
        url = st.text_input("GET API URL")
        if st.button("Load API records", type="primary"):
            try:
                df = load_api_data(url=url or None)
                st.success(f"Loaded {len(df)} records.")
                st.dataframe(df, hide_index=True, width="stretch")
                st.download_button(
                    "Download imported records",
                    df.to_csv(index=False).encode("utf-8"),
                    "external_api_records.csv",
                    mime="text/csv",
                )
            except Exception as exc:
                st.error(str(exc))
    else:
        database_url = st.text_input("Database URL")
        query = st.text_area("SQL SELECT query")
        if st.button("Run import query", type="primary"):
            try:
                df = load_database_query(database_url or None, query or None)
                st.success(f"Loaded {len(df)} records.")
                st.dataframe(df, hide_index=True, width="stretch")
            except Exception as exc:
                st.error(str(exc))

with tab2:
    sms_ready, sms_name, sms_missing = sms_provider_status()
    whatsapp_ready, whatsapp_name, whatsapp_missing = (
        whatsapp_provider_status()
    )

    if not sms_ready:
        st.caption(
            f"{sms_name} is missing: "
            + ", ".join(sms_missing)
        )
    if not whatsapp_ready:
        st.caption(
            f"{whatsapp_name} is missing: "
            + ", ".join(whatsapp_missing)
        )

    channel = st.segmented_control(
        "Channel",
        options=["Email", "SMS", "WhatsApp"],
        selection_mode="single",
    )
    recipient = st.text_input("Recipient")
    message = st.text_area("Message")

    if st.button("Send test notification", type="primary"):
        if not recipient or not message:
            st.error("Enter a recipient and message.")
        else:
            if channel == "Email":
                success, detail = send_email(recipient, "Business Intelligence AI", message)
            elif channel == "SMS":
                success, detail = send_sms(recipient, message)
            else:
                success, detail = send_whatsapp(recipient, message)

            if success:
                st.success(detail)
            else:
                st.warning(detail)

with tab3:
    st.subheader("Automatic stock alerts")
    st.caption(
        "Configure recipients and the low-stock threshold after deployment. "
        "Provider API credentials remain deployment environment secrets."
    )

    if not business_id:
        st.warning("Select a business before configuring notifications.")
    else:
        try:
            settings = api_request(
                f"/notifications/settings?business_id={business_id}",
                method="GET",
                token=token,
            )
        except (ValueError, ConnectionError) as exc:
            st.error(str(exc))
            st.stop()

        with st.form("stock_notification_settings"):
            email_enabled = st.checkbox(
                "Send email alerts",
                value=settings.get("email_enabled", True),
            )
            notification_email = st.text_input(
                "Notification email",
                value=settings.get("notification_email") or "",
            )
            sms_enabled = st.checkbox(
                "Send SMS alerts",
                value=settings.get("sms_enabled", False),
            )
            sms_phone = st.text_input(
                "SMS recipient phone",
                value=settings.get("sms_recipient_phone") or "",
            )
            whatsapp_enabled = st.checkbox(
                "Send WhatsApp alerts",
                value=settings.get("whatsapp_enabled", False),
            )
            whatsapp_phone = st.text_input(
                "WhatsApp recipient phone",
                value=settings.get("whatsapp_recipient_phone") or "",
            )
            threshold = st.number_input(
                "Low-stock threshold",
                min_value=0.0,
                value=float(settings.get("low_stock_threshold", 10)),
                step=1.0,
            )
            submitted = st.form_submit_button(
                "Save stock notification settings",
                type="primary",
            )

        if submitted:
            if email_enabled and not notification_email.strip():
                st.error("Enter a notification email or disable email alerts.")
            elif sms_enabled and not sms_phone.strip():
                st.error("Enter an SMS recipient or disable SMS alerts.")
            elif whatsapp_enabled and not whatsapp_phone.strip():
                st.error("Enter a WhatsApp recipient or disable WhatsApp alerts.")
            else:
                try:
                    api_request(
                        f"/notifications/settings?business_id={business_id}",
                        method="PUT",
                        token=token,
                        data={
                            "email_enabled": email_enabled,
                            "notification_email": notification_email.strip(),
                            "sms_enabled": sms_enabled,
                            "sms_recipient_phone": sms_phone.strip(),
                            "whatsapp_enabled": whatsapp_enabled,
                            "whatsapp_recipient_phone": whatsapp_phone.strip(),
                            "low_stock_threshold": threshold,
                        },
                    )
                    st.success("Stock notification settings saved.")
                    st.rerun()
                except (ValueError, ConnectionError) as exc:
                    st.error(str(exc))
