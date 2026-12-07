"""Data Management page: CSV/Excel upload, column mapping, validation, API ingestion, and history."""

from __future__ import annotations

import json

import pandas as pd
import streamlit as st

from app.api_client import ApiError, api_request, get_active_business_id

business_id = get_active_business_id()
if not business_id:
    st.warning("Select a business to manage datasets.")
    st.stop()

tab_upload, tab_demo, tab_integrations, tab_history = st.tabs(
    [
        ":material/upload_file: Upload CSV / Excel",
        ":material/science: Sample dataset",
        ":material/hub: API & DB connectors",
        ":material/history: Upload history",
    ]
)

with tab_upload:
    with st.container(border=True):
        st.subheader("Upload business data (.csv or .xlsx)")
        st.caption(
            "Upload sales transactions, product catalogs, or inventory logs. "
            "Map your file columns to our standard schema and inspect any validation errors before or after import."
        )

        u1, u2 = st.columns([1, 2])
        with u1:
            dataset_type = st.selectbox(
                "Dataset type",
                options=["sales", "products", "inventory"],
                key="dm_dataset_type",
            )
        with u2:
            uploaded_file = st.file_uploader(
                "Choose CSV or Excel file",
                type=["csv", "xlsx"],
                key="dm_file_uploader",
            )

        if uploaded_file is not None:
            file_bytes = uploaded_file.getvalue()
            sheet_name = None

            try:
                preview = api_request(
                    "/data/preview",
                    method="POST",
                    params={"business_id": business_id},
                    data={"dataset_type": dataset_type},
                    files={"file": (uploaded_file.name, file_bytes)},
                )
            except ApiError as exc:
                st.error(str(exc))
                preview = None

            if preview:
                sheets = preview.get("sheets", [])
                if sheets:
                    sheet_name = st.selectbox("Select Excel worksheet", options=sheets, key="dm_sheet")
                    if sheet_name != sheets[0]:
                        try:
                            preview = api_request(
                                "/data/preview",
                                method="POST",
                                params={"business_id": business_id},
                                data={"dataset_type": dataset_type, "sheet_name": sheet_name},
                                files={"file": (uploaded_file.name, file_bytes)},
                            )
                        except ApiError as exc:
                            st.error(str(exc))

                st.caption(
                    f"Detected {preview.get('total_rows', 0):,} row(s) and {len(preview.get('columns', []))} column(s)."
                )

                st.markdown("**Data preview (first 15 rows)**")
                preview_df = pd.DataFrame(preview.get("preview_rows", []))
                if not preview_df.empty:
                    st.dataframe(preview_df, hide_index=True)

                st.markdown("**Column mapping to standard schema**")
                src_cols = ["(Not mapped)"] + preview.get("columns", [])
                suggested = preview.get("suggested_mapping", {})
                req_fields = preview.get("required_fields", [])
                opt_fields = preview.get("optional_fields", [])

                mapping_choices: dict[str, str] = {}
                m_col1, m_col2 = st.columns(2)
                with m_col1:
                    st.caption("Required schema fields")
                    for field in req_fields:
                        default_src = suggested.get(field, "(Not mapped)")
                        idx = src_cols.index(default_src) if default_src in src_cols else 0
                        chosen = st.selectbox(
                            f"{field} *",
                            options=src_cols,
                            index=idx,
                            key=f"map_req_{field}",
                        )
                        if chosen != "(Not mapped)":
                            mapping_choices[field] = chosen
                with m_col2:
                    st.caption("Optional schema fields")
                    for field in opt_fields:
                        default_src = suggested.get(field, "(Not mapped)")
                        idx = src_cols.index(default_src) if default_src in src_cols else 0
                        chosen = st.selectbox(
                            field,
                            options=src_cols,
                            index=idx,
                            key=f"map_opt_{field}",
                        )
                        if chosen != "(Not mapped)":
                            mapping_choices[field] = chosen

                if st.button(
                    "Validate & import dataset",
                    type="primary",
                    icon=":material/cloud_upload:",
                    key="dm_import_btn",
                ):
                    try:
                        with st.spinner("Validating records and saving to database..."):
                            res = api_request(
                                "/data/upload",
                                method="POST",
                                params={"business_id": business_id},
                                data={
                                    "dataset_type": dataset_type,
                                    "sheet_name": sheet_name or "",
                                    "column_mapping": json.dumps(mapping_choices),
                                },
                                files={"file": (uploaded_file.name, file_bytes)},
                                timeout=120,
                            )
                        status_val = res.get("status")
                        if status_val == "success":
                            st.success(
                                f"Import complete: {res.get('inserted_rows', 0):,} row(s) imported."
                            )
                        elif status_val in ("partial", "duplicate_only"):
                            st.warning(
                                f"Import finished ({status_val}): {res.get('inserted_rows', 0):,} inserted, "
                                f"{res.get('duplicate_rows', 0):,} duplicates skipped, "
                                f"{res.get('error_rows', 0):,} invalid row(s) flagged."
                            )
                        else:
                            st.error(
                                f"Import failed: {res.get('error_rows', 0)} error(s) found."
                            )

                        for warn in res.get("warnings", []):
                            st.caption(f"Note: {warn}")

                        err_list = res.get("errors", [])
                        if err_list:
                            st.markdown("**Row validation error report**")
                            st.dataframe(pd.DataFrame(err_list), hide_index=True)
                    except ApiError as exc:
                        st.error(str(exc))

with tab_demo:
    with st.container(border=True):
        st.subheader("14-month retail & grocery demonstration dataset")
        st.write(
            "Load 16 grocery/retail SKUs, 14 months of daily order transactions with weekday/weekend & seasonal demand patterns, "
            "and bi-weekly inventory records. All demonstration records are clearly tagged so you can clear them anytime."
        )
        d1, d2 = st.columns(2)
        with d1:
            if st.button(
                "Load demonstration dataset",
                type="primary",
                icon=":material/dataset:",
                key="dm_load_demo",
            ):
                try:
                    with st.spinner("Loading 14-month demonstration dataset..."):
                        out = api_request(
                            "/data/load-sample",
                            method="POST",
                            params={"business_id": business_id},
                            timeout=120,
                        )
                    st.success(out.get("message", "Demonstration data loaded."))
                except ApiError as exc:
                    st.error(str(exc))
        with d2:
            if st.button(
                "Clear demonstration dataset",
                icon=":material/delete_sweep:",
                key="dm_clear_demo",
            ):
                try:
                    out = api_request(
                        "/data/clear-sample",
                        method="DELETE",
                        params={"business_id": business_id},
                    )
                    st.success(
                        f"Cleared {out.get('deleted_sales', 0)} sample sales, "
                        f"{out.get('deleted_inventory', 0)} inventory rows, and "
                        f"{out.get('deleted_products', 0)} sample products."
                    )
                except ApiError as exc:
                    st.error(str(exc))

with tab_integrations:
    with st.container(border=True):
        st.subheader("REST API & external database ingestion architecture")
        st.write(
            "External POS systems, dark-store order webhooks (Blinkit/Zepto/Shopify-style feeds), and SQL databases "
            "can push or sync records directly into your isolated business tenant via `/data/ingest-api` and `ingestion/db_connector.py`."
        )
        with st.form("api_ingest_test_form"):
            src_name = st.text_input("Source integration name", value="POS Webhook Sync")
            ds_type = st.selectbox("Target schema", options=["sales", "products", "inventory"])
            sample_json = json.dumps(
                [
                    {
                        "transaction_id": "POS-9001",
                        "order_date": "2026-12-06",
                        "product_id": "SKU-101",
                        "product_name": "Organic Whole Milk 1L",
                        "category": "Dairy & Bakery",
                        "quantity": 3,
                        "unit_price": 3.99,
                        "cost_price": 2.40,
                        "payment_method": "UPI / Digital Wallet",
                    }
                ],
                indent=2,
            )
            payload_text = st.text_area("JSON records payload", value=sample_json, height=220)
            if st.form_submit_button("Ingest JSON payload via API", type="primary"):
                try:
                    records = json.loads(payload_text)
                    res = api_request(
                        "/data/ingest-api",
                        method="POST",
                        params={"business_id": business_id},
                        json_body={
                            "dataset_type": ds_type,
                            "source_name": src_name,
                            "records": records,
                        },
                    )
                    st.success(
                        f"API ingestion {res.get('status')}: {res.get('inserted_rows', 0)} inserted, "
                        f"{res.get('duplicate_rows', 0)} duplicates."
                    )
                except json.JSONDecodeError:
                    st.error("Payload must be valid JSON array of objects.")
                except ApiError as exc:
                    st.error(str(exc))

with tab_history:
    with st.container(border=True):
        st.subheader("Import & validation audit history")
        try:
            hist = api_request("/data/history", params={"business_id": business_id})
        except ApiError as exc:
            st.error(str(exc))
            hist = []

        if not hist:
            st.caption("No data imports recorded for this business yet.")
        else:
            hist_df = pd.DataFrame(hist)
            st.dataframe(
                hist_df[
                    [
                        "id",
                        "created_at",
                        "file_name",
                        "file_type",
                        "dataset_type",
                        "status",
                        "total_rows",
                        "inserted_rows",
                        "duplicate_rows",
                        "error_rows",
                    ]
                ],
                hide_index=True,
            )
            with_errors = [h for h in hist if h.get("errors")]
            if with_errors:
                sel_id = st.selectbox(
                    "Inspect validation errors for upload ID",
                    options=[h["id"] for h in with_errors],
                )
                chosen = next(h for h in with_errors if h["id"] == sel_id)
                st.dataframe(pd.DataFrame(chosen["errors"]), hide_index=True)
