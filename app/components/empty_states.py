"""Helpful empty states with instant sample-data onboarding."""

from __future__ import annotations

import streamlit as st

from app.api_client import ApiError, api_request, get_active_business_id


def render_no_data_empty_state(context_label: str = "analytics") -> None:
    """Show clear onboarding options when a business has no records yet."""
    business_id = get_active_business_id()
    with st.container(border=True):
        st.subheader("No business data loaded yet")
        st.write(
            f"Your business workspace is isolated and ready for {context_label}. "
            "Upload your own CSV or Excel sales files in Data Management, or load the "
            "14-month demonstration retail dataset below to explore every feature immediately."
        )
        col1, col2 = st.columns([1, 1])
        with col1:
            if st.button(
                "Load 14-month demo dataset",
                type="primary",
                icon=":material/dataset:",
                key=f"load_sample_empty_{context_label}",
            ):
                try:
                    with st.spinner("Importing 14-month retail demonstration data..."):
                        api_request(
                            "/data/load-sample",
                            method="POST",
                            params={"business_id": business_id},
                        )
                    st.success("Demonstration dataset loaded successfully!")
                    st.rerun()
                except ApiError as exc:
                    st.error(str(exc))
        with col2:
            if st.button(
                "Go to Data Management",
                icon=":material/upload_file:",
                key=f"goto_upload_{context_label}",
            ):
                from pathlib import Path

                st.switch_page(
                    Path(__file__).resolve().parents[1] / "pages" / "07_data_management.py"
                )
