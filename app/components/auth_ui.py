"""Authentication UI: Login and Business Owner Registration."""

from __future__ import annotations

import streamlit as st

from app.api_client import ApiError, api_request
from app.config import (
    APP_TITLE,
    BUSINESS_CATEGORIES,
    COUNTRY_TO_CURRENCY,
    SUPPORTED_COUNTRIES,
    get_currency_symbol,
)


def _store_session(auth_payload: dict) -> None:
    user = auth_payload.get("user", {})
    businesses = user.get("businesses", [])
    st.session_state["access_token"] = auth_payload.get("access_token")
    st.session_state["user"] = user
    st.session_state["businesses"] = businesses
    if businesses:
        st.session_state["active_business"] = businesses[0]
    else:
        st.session_state["active_business"] = None


def logout() -> None:
    """Clear authentication session state."""
    for key in ("access_token", "user", "businesses", "active_business"):
        st.session_state.pop(key, None)


def render_auth_page() -> None:
    """Render clean SaaS Login and Registration experience."""
    _, center_col, _ = st.columns([1, 2.2, 1])
    with center_col:
        st.title(APP_TITLE, icon=":material/analytics:")
        st.caption(
            "Real-time retail analytics, intelligent inventory monitoring, and AI sales forecasting."
        )

        tab_login, tab_register = st.tabs(
            [":material/login: Sign in", ":material/person_add: Create account"]
        )

        with tab_login:
            with st.container(border=True):
                st.subheader("Welcome back")
                st.caption("Sign in with your business owner credentials.")
                with st.form("login_form", clear_on_submit=False):
                    email = st.text_input(
                        "Email address",
                        placeholder="owner@store.com",
                        key="login_email",
                    )
                    password = st.text_input(
                        "Password",
                        type="password",
                        placeholder="Enter your password",
                        key="login_password",
                    )
                    submitted = st.form_submit_button(
                        "Sign in",
                        type="primary",
                        icon=":material/login:",
                    )

                if submitted:
                    if not email.strip() or not password:
                        st.error("Please enter both email address and password.")
                    else:
                        try:
                            with st.spinner("Authenticating..."):
                                result = api_request(
                                    "/auth/login",
                                    method="POST",
                                    json_body={
                                        "email": email.strip(),
                                        "password": password,
                                    },
                                )
                            _store_session(result)
                            st.success("Signed in successfully.")
                            st.rerun()
                        except ApiError as exc:
                            st.error(str(exc))

        with tab_register:
            with st.container(border=True):
                st.subheader("Create your business account")
                st.caption(
                    "Each owner account receives an isolated workspace for sales, inventory, and forecasts."
                )
                with st.form("register_form", clear_on_submit=False):
                    col1, col2 = st.columns(2)
                    with col1:
                        full_name = st.text_input(
                            "Full name", placeholder="Aarav Sharma"
                        )
                        email = st.text_input(
                            "Email address", placeholder="aarav@freshmart.com"
                        )
                        business_category = st.selectbox(
                            "Business category", options=BUSINESS_CATEGORIES
                        )
                        password = st.text_input(
                            "Password",
                            type="password",
                            help="Minimum 8 characters with at least one letter and one number.",
                        )
                    with col2:
                        business_name = st.text_input(
                            "Business name", placeholder="FreshMart Express"
                        )
                        phone_number = st.text_input(
                            "Phone number", placeholder="+1 555 234 5678"
                        )
                        business_location = st.text_input(
                            "City / Business location", placeholder="Hyderabad"
                        )
                        confirm_password = st.text_input(
                            "Confirm password", type="password"
                        )

                    country = st.selectbox(
                        "Country (sets reporting currency automatically)",
                        options=SUPPORTED_COUNTRIES,
                        index=0,
                    )
                    mapped_curr = COUNTRY_TO_CURRENCY.get(country, "USD")
                    st.caption(
                        f"Reporting currency for {country}: **{mapped_curr} ({get_currency_symbol(mapped_curr).strip()})**"
                    )
                    register_btn = st.form_submit_button(
                        "Create account",
                        type="primary",
                        icon=":material/how_to_reg:",
                    )

                if register_btn:
                    if not all(
                        [
                            full_name.strip(),
                            business_name.strip(),
                            email.strip(),
                            phone_number.strip(),
                            business_location.strip(),
                            password,
                            confirm_password,
                        ]
                    ):
                        st.error("Please complete all required registration fields.")
                    elif password != confirm_password:
                        st.error("Password and confirm password do not match.")
                    else:
                        try:
                            with st.spinner("Creating workspace..."):
                                result = api_request(
                                    "/auth/register",
                                    method="POST",
                                    json_body={
                                        "full_name": full_name.strip(),
                                        "business_name": business_name.strip(),
                                        "email": email.strip(),
                                        "phone_number": phone_number.strip(),
                                        "password": password,
                                        "confirm_password": confirm_password,
                                        "business_category": business_category,
                                        "business_location": business_location.strip(),
                                        "country": country,
                                        "currency": mapped_curr,
                                    },
                                )
                            _store_session(result)
                            st.success(
                                "Account created! Your private business workspace is ready."
                            )
                            st.rerun()
                        except ApiError as exc:
                            st.error(str(exc))
