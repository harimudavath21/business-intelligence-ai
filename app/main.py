"""Main Streamlit multipage application entrypoint."""

from __future__ import annotations

import sys
from pathlib import Path

APP_DIR = Path(__file__).resolve().parent
ROOT_DIR = APP_DIR.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

import streamlit as st

from app.components.auth_ui import render_auth_page
from app.components.sidebar import render_sidebar_context
from app.config import APP_TITLE

st.set_page_config(
    page_title=APP_TITLE,
    page_icon=":material/analytics:",
    layout="wide",
    initial_sidebar_state="expanded",
)


def _init_session_defaults() -> None:
    for key, default in (
        ("access_token", None),
        ("user", None),
        ("businesses", []),
        ("active_business", None),
    ):
        if key not in st.session_state:
            st.session_state[key] = default


_init_session_defaults()

if not st.session_state.get("access_token"):
    auth_nav = st.navigation(
        [
            st.Page(
                render_auth_page,
                title="Sign in",
                icon=":material/login:",
                default=True,
            )
        ],
        position="hidden",
    )
    auth_nav.run()
else:
    active_business = render_sidebar_context()
    if active_business is None:
        st.warning("No business found for your account. Please create one in Business Settings.")

    pages_dir = APP_DIR / "pages"
    pages = {
        "Analytics": [
            st.Page(
                pages_dir / "01_dashboard.py",
                title="Executive dashboard",
                icon=":material/dashboard:",
                url_path="dashboard",
                default=True,
            ),
            st.Page(
                pages_dir / "02_sales_analytics.py",
                title="Sales analytics",
                icon=":material/bar_chart:",
                url_path="sales_analytics",
            ),
            st.Page(
                pages_dir / "04_product_insights.py",
                title="Product insights",
                icon=":material/inventory_2:",
                url_path="product_insights",
            ),
        ],
        "AI & Forecasting": [
            st.Page(
                pages_dir / "03_sales_forecasting.py",
                title="Sales forecasting",
                icon=":material/trending_up:",
                url_path="sales_forecasting",
            ),
            st.Page(
                pages_dir / "06_product_demand_forecasting.py",
                title="Demand forecasting",
                icon=":material/query_stats:",
                url_path="product_demand_forecasting",
            ),
        ],
        "Operations & Data": [
            st.Page(
                pages_dir / "05_inventory_intelligence.py",
                title="Inventory intelligence",
                icon=":material/warehouse:",
                url_path="inventory_intelligence",
            ),
            st.Page(
                pages_dir / "07_data_management.py",
                title="Data management",
                icon=":material/upload_file:",
                url_path="data_management",
            ),
            st.Page(
                pages_dir / "08_reports_and_exports.py",
                title="Reports & exports",
                icon=":material/download:",
                url_path="reports_and_exports",
            ),
            st.Page(
                pages_dir / "09_business_settings.py",
                title="Business settings",
                icon=":material/settings:",
                url_path="business_settings",
            ),
        ],
    }

    current_page = st.navigation(pages, position="sidebar")
    st.title(current_page.title, icon=current_page.icon)
    current_page.run()
