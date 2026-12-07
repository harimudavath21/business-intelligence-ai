"""Business Settings and Multi-Business Tenant Management page."""

from __future__ import annotations

import streamlit as st

from app.api_client import ApiError, api_request, get_active_business
from app.components.sidebar import refresh_businesses
from app.config import (
    BUSINESS_CATEGORIES,
    COUNTRY_TO_CURRENCY,
    CURRENCIES,
    SUPPORTED_COUNTRIES,
    get_currency_symbol,
)

user = st.session_state.get("user") or {}
active_biz = get_active_business()


def _detect_country_index(location_str: str) -> int:
    loc_lower = (location_str or "").lower()
    for idx, c in enumerate(SUPPORTED_COUNTRIES):
        if c.lower() in loc_lower:
            return idx
    return 0


col_left, col_right = st.columns(2)

with col_left:
    with st.container(border=True):
        st.subheader("Owner profile")
        st.write(f"**Name:** {user.get('full_name', '')}")
        st.write(f"**Email:** {user.get('email', '')}")
        st.write(f"**Phone:** {user.get('phone_number', '')}")
        st.write(f"**Role:** {user.get('role', 'owner').title()}")

    if active_biz:
        with st.container(border=True):
            st.subheader("Active business configuration")
            with st.form("update_biz_form"):
                b_name = st.text_input(
                    "Business name", value=active_biz.get("business_name", "")
                )
                cur_cat = active_biz.get("category", BUSINESS_CATEGORIES[0])
                cat_idx = (
                    BUSINESS_CATEGORIES.index(cur_cat)
                    if cur_cat in BUSINESS_CATEGORIES
                    else 0
                )
                b_cat = st.selectbox(
                    "Business category", options=BUSINESS_CATEGORIES, index=cat_idx
                )
                b_loc = st.text_input(
                    "Location", value=active_biz.get("location", "")
                )
                country_choice = st.selectbox(
                    "Country (automatically maps currency)",
                    options=["(Keep / Auto-detect from location)"] + SUPPORTED_COUNTRIES,
                    index=0,
                )
                cur_curr = active_biz.get("currency", "USD")
                curr_idx = CURRENCIES.index(cur_curr) if cur_curr in CURRENCIES else 0
                manual_curr = st.selectbox(
                    "Currency override (optional)",
                    options=["(Use country currency)"] + CURRENCIES,
                    index=0,
                    help=f"Currently active: {cur_curr} ({get_currency_symbol(cur_curr).strip()})",
                )
                b_lead = st.number_input(
                    "Default supplier lead time (days)",
                    min_value=1,
                    max_value=180,
                    value=int(active_biz.get("default_lead_time_days", 7)),
                )
                if st.form_submit_button("Save business settings", type="primary"):
                    sel_country = (
                        None
                        if country_choice.startswith("(Keep")
                        else country_choice
                    )
                    sel_currency = (
                        COUNTRY_TO_CURRENCY.get(sel_country)
                        if sel_country
                        else (
                            None
                            if manual_curr.startswith("(Use")
                            else manual_curr
                        )
                    )
                    if not manual_curr.startswith("(Use"):
                        sel_currency = manual_curr
                    try:
                        api_request(
                            f"/businesses/{active_biz['id']}",
                            method="PUT",
                            json_body={
                                "business_name": b_name.strip(),
                                "category": b_cat,
                                "location": b_loc.strip(),
                                "country": sel_country,
                                "currency": sel_currency,
                                "default_lead_time_days": int(b_lead),
                            },
                        )
                        refresh_businesses()
                        st.success("Business settings and currency updated.")
                        st.rerun()
                    except ApiError as exc:
                        st.error(str(exc))

with col_right:
    with st.container(border=True):
        st.subheader("Add another business")
        st.caption(
            "Manage multiple retail stores, dark stores, or e-commerce brands under one owner login with strict per-business isolation."
        )
        with st.form("create_biz_form"):
            new_name = st.text_input(
                "New business name", placeholder="CityMart Express"
            )
            new_cat = st.selectbox(
                "Category", options=BUSINESS_CATEGORIES, key="new_biz_cat"
            )
            new_loc = st.text_input(
                "City / Location", placeholder="Bengaluru", key="new_biz_loc"
            )
            new_country = st.selectbox(
                "Country",
                options=SUPPORTED_COUNTRIES,
                index=0,
                key="new_biz_country",
            )
            mapped = COUNTRY_TO_CURRENCY.get(new_country, "USD")
            st.caption(
                f"Auto-mapped currency: **{mapped} ({get_currency_symbol(mapped).strip()})**"
            )
            new_lead = st.number_input(
                "Default lead time (days)", min_value=1, max_value=180, value=7
            )
            if st.form_submit_button("Create business workspace", type="primary"):
                if not new_name.strip() or not new_loc.strip():
                    st.error("Business name and location are required.")
                else:
                    try:
                        created = api_request(
                            "/businesses",
                            method="POST",
                            json_body={
                                "business_name": new_name.strip(),
                                "category": new_cat,
                                "location": new_loc.strip(),
                                "country": new_country,
                                "currency": mapped,
                                "default_lead_time_days": int(new_lead),
                            },
                        )
                        refresh_businesses()
                        st.session_state["active_business"] = created
                        st.success(
                            f"Created workspace '{created['business_name']}' ({created['currency']})."
                        )
                        st.rerun()
                    except ApiError as exc:
                        st.error(str(exc))
