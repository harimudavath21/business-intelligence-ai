"""Sidebar workspace switcher, user session controls, and data quick-actions."""

from __future__ import annotations

import streamlit as st

from app.api_client import ApiError, api_request, get_active_business
from app.components.auth_ui import logout


def render_sidebar_context() -> dict | None:
    """Render authenticated user info, business selector, and logout button in sidebar."""
    user = st.session_state.get("user") or {}
    businesses = st.session_state.get("businesses") or []
    active = get_active_business()

    with st.sidebar:
        with st.container(border=True):
            st.markdown(f"**{user.get('full_name', 'Business Owner')}**")
            st.caption(user.get("email", ""))

            if businesses:
                labels = {
                    f"{b['business_name']} ({b['category']})": b for b in businesses
                }
                current_label = next(
                    (
                        lbl
                        for lbl, b in labels.items()
                        if active and b["id"] == active["id"]
                    ),
                    list(labels.keys())[0],
                )
                selected_label = st.selectbox(
                    "Active business",
                    options=list(labels.keys()),
                    index=list(labels.keys()).index(current_label),
                    key="sidebar_business_selector",
                )
                selected_biz = labels[selected_label]
                if not active or selected_biz["id"] != active["id"]:
                    st.session_state["active_business"] = selected_biz
                    st.rerun()
                active = selected_biz

                st.caption(
                    f":material/location_on: {active.get('location', 'Unknown')} · "
                    f"Currency: {active.get('currency', 'USD')}"
                )

        if st.button(
            "Sign out",
            icon=":material/logout:",
            width="stretch",
            key="sidebar_logout_btn",
        ):
            logout()
            st.rerun()

        st.caption("Tip: Switch Light/Dark mode anytime from the top-right ⋮ Settings menu.")

    return active


def refresh_businesses() -> None:
    """Reload owned businesses from backend into session state."""
    try:
        businesses = api_request("/businesses", method="GET")
        if isinstance(businesses, list) and businesses:
            st.session_state["businesses"] = businesses
            active = st.session_state.get("active_business")
            if not active or active["id"] not in {b["id"] for b in businesses}:
                st.session_state["active_business"] = businesses[0]
            else:
                st.session_state["active_business"] = next(
                    b for b in businesses if b["id"] == active["id"]
                )
    except ApiError:
        pass
