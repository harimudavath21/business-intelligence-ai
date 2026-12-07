"""Reports and CSV/Excel Exports page."""

from __future__ import annotations

import streamlit as st

from app.api_client import ApiError, api_request, get_active_business_id

business_id = get_active_business_id()
if not business_id:
    st.warning("Select a business to generate reports.")
    st.stop()

with st.container(border=True):
    st.subheader("Report filters")
    r1, r2 = st.columns([1.4, 1])
    with r1:
        date_range = st.date_input(
            "Date range (Sales, Products & Executive Summary)",
            value=(),
            key="rep_dates",
        )
    with r2:
        fc_horizon = st.selectbox(
            "Forecast report horizon (days)", options=[7, 30, 60, 90], index=1
        )

start_d = (
    date_range[0].isoformat()
    if isinstance(date_range, (tuple, list)) and len(date_range) == 2
    else None
)
end_d = (
    date_range[1].isoformat()
    if isinstance(date_range, (tuple, list)) and len(date_range) == 2
    else None
)

# Executive Summary Multi-Sheet Workbook (generated on click for fast page loads)
with st.container(border=True):
    st.subheader("Executive business performance summary")
    st.caption(
        "Multi-sheet Excel workbook containing Executive KPIs, Monthly Revenue, "
        "Product Performance, Inventory Status, and AI Insights."
    )
    if st.button(
        "Prepare Executive Summary (.xlsx)",
        type="primary",
        icon=":material/summarize:",
        key="prep_summary_btn",
    ):
        try:
            with st.spinner("Building multi-sheet Excel workbook..."):
                st.session_state["rep_summary_xlsx"] = api_request(
                    "/reports/summary",
                    params={
                        "business_id": business_id,
                        "start_date": start_d,
                        "end_date": end_d,
                    },
                    raw_response=True,
                    timeout=120,
                )
        except ApiError as exc:
            st.error(str(exc))

    if st.session_state.get("rep_summary_xlsx"):
        st.download_button(
            "Download Executive Summary (.xlsx)",
            data=st.session_state["rep_summary_xlsx"],
            file_name=f"executive_summary_biz_{business_id}.xlsx",
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            icon=":material/download:",
        )

c1, c2 = st.columns(2)
with c1:
    with st.container(border=True):
        st.subheader("Sales & revenue report")
        st.caption("Transaction-level revenue, unit cost, discounts, and profit.")
        fmt_sales = st.segmented_control(
            "Format", options=["CSV", "Excel (.xlsx)"], default="CSV", key="fmt_sales"
        )
        if st.button("Prepare Sales Report", icon=":material/receipt_long:", key="prep_sales"):
            ext = "xlsx" if fmt_sales == "Excel (.xlsx)" else "csv"
            try:
                with st.spinner("Generating sales export..."):
                    st.session_state["rep_sales_bytes"] = (
                        api_request(
                            "/reports/sales",
                            params={
                                "business_id": business_id,
                                "format": ext,
                                "start_date": start_d,
                                "end_date": end_d,
                            },
                            raw_response=True,
                            timeout=120,
                        ),
                        ext,
                    )
            except ApiError as exc:
                st.error(str(exc))
        if st.session_state.get("rep_sales_bytes"):
            data_bytes, ext = st.session_state["rep_sales_bytes"]
            mime = (
                "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
                if ext == "xlsx"
                else "text/csv"
            )
            st.download_button(
                f"Download Sales ({ext.upper()})",
                data=data_bytes,
                file_name=f"sales_report_biz_{business_id}.{ext}",
                mime=mime,
                icon=":material/download:",
            )

with c2:
    with st.container(border=True):
        st.subheader("Product performance report")
        st.caption("SKU rankings, units sold, profit margins, and recent demand momentum.")
        fmt_prod = st.segmented_control(
            "Format", options=["CSV", "Excel (.xlsx)"], default="CSV", key="fmt_prod"
        )
        if st.button("Prepare Product Report", icon=":material/inventory_2:", key="prep_prod"):
            ext = "xlsx" if fmt_prod == "Excel (.xlsx)" else "csv"
            try:
                with st.spinner("Generating product export..."):
                    st.session_state["rep_prod_bytes"] = (
                        api_request(
                            "/reports/products",
                            params={
                                "business_id": business_id,
                                "format": ext,
                                "start_date": start_d,
                                "end_date": end_d,
                            },
                            raw_response=True,
                        ),
                        ext,
                    )
            except ApiError as exc:
                st.error(str(exc))
        if st.session_state.get("rep_prod_bytes"):
            data_bytes, ext = st.session_state["rep_prod_bytes"]
            mime = (
                "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
                if ext == "xlsx"
                else "text/csv"
            )
            st.download_button(
                f"Download Products ({ext.upper()})",
                data=data_bytes,
                file_name=f"products_report_biz_{business_id}.{ext}",
                mime=mime,
                icon=":material/download:",
            )

c3, c4 = st.columns(2)
with c3:
    with st.container(border=True):
        st.subheader("Inventory & reorder report")
        st.caption("Current stock, days until stockout, reorder points, and suggested order quantities.")
        fmt_inv = st.segmented_control(
            "Format", options=["CSV", "Excel (.xlsx)"], default="CSV", key="fmt_inv"
        )
        if st.button("Prepare Inventory Report", icon=":material/warehouse:", key="prep_inv"):
            ext = "xlsx" if fmt_inv == "Excel (.xlsx)" else "csv"
            try:
                with st.spinner("Generating inventory export..."):
                    st.session_state["rep_inv_bytes"] = (
                        api_request(
                            "/reports/inventory",
                            params={"business_id": business_id, "format": ext},
                            raw_response=True,
                        ),
                        ext,
                    )
            except ApiError as exc:
                st.error(str(exc))
        if st.session_state.get("rep_inv_bytes"):
            data_bytes, ext = st.session_state["rep_inv_bytes"]
            mime = (
                "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
                if ext == "xlsx"
                else "text/csv"
            )
            st.download_button(
                f"Download Inventory ({ext.upper()})",
                data=data_bytes,
                file_name=f"inventory_report_biz_{business_id}.{ext}",
                mime=mime,
                icon=":material/download:",
            )

with c4:
    with st.container(border=True):
        st.subheader("AI sales forecast report")
        st.caption(f"Day-wise revenue predictions with 80% confidence bounds ({fc_horizon} days).")
        fmt_fc = st.segmented_control(
            "Format", options=["CSV", "Excel (.xlsx)"], default="CSV", key="fmt_fc"
        )
        if st.button("Prepare Forecast Report", icon=":material/trending_up:", key="prep_fc"):
            ext = "xlsx" if fmt_fc == "Excel (.xlsx)" else "csv"
            try:
                with st.spinner("Generating forecast export..."):
                    st.session_state["rep_fc_bytes"] = (
                        api_request(
                            "/reports/forecast",
                            params={
                                "business_id": business_id,
                                "horizon_days": fc_horizon,
                                "format": ext,
                            },
                            raw_response=True,
                            timeout=90,
                        ),
                        ext,
                    )
            except ApiError as exc:
                st.error(str(exc))
        if st.session_state.get("rep_fc_bytes"):
            data_bytes, ext = st.session_state["rep_fc_bytes"]
            mime = (
                "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
                if ext == "xlsx"
                else "text/csv"
            )
            st.download_button(
                f"Download Forecast ({ext.upper()})",
                data=data_bytes,
                file_name=f"forecast_report_biz_{business_id}.{ext}",
                mime=mime,
                icon=":material/download:",
            )
