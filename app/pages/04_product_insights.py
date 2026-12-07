"""Product Insights and Catalog Management page."""

from __future__ import annotations

import pandas as pd
import plotly.express as px
import streamlit as st

from app.api_client import ApiError, api_request, get_active_business, get_active_business_id
from app.components.charts import bar_chart, line_trend_chart
from app.components.empty_states import render_no_data_empty_state
from app.components.metrics import currency_symbol
from app.config import PLOTLY_PALETTE

business_id = get_active_business_id()
active_biz = get_active_business() or {}
sym = currency_symbol(active_biz.get("currency"))

if not business_id:
    st.warning("Select a business to view product insights.")
    st.stop()

try:
    with st.spinner("Analyzing product performance..."):
        insights = api_request("/products/insights", params={"business_id": business_id})
        catalog = api_request("/products", params={"business_id": business_id})
except ApiError as exc:
    st.error(str(exc))
    st.stop()

prod_list = insights.get("products", [])
if not prod_list and not catalog:
    render_no_data_empty_state("product insights")
    st.stop()

tab_perf, tab_catalog = st.tabs(
    [":material/leaderboard: Performance insights", ":material/edit_note: Product catalog"]
)

with tab_perf:
    if not prod_list:
        st.info("No product sales recorded yet. Upload sales transactions to inspect product performance.")
    else:
        p_df = pd.DataFrame(prod_list)
        c1, c2 = st.columns(2)
        with c1:
            with st.container(border=True):
                st.subheader("Highest-revenue products")
                rev_df = pd.DataFrame(insights.get("highest_revenue", []))
                st.plotly_chart(
                    bar_chart(
                        rev_df.sort_values("revenue", ascending=True),
                        x="product_name",
                        y="revenue",
                        horizontal=True,
                        y_title=f"Revenue ({sym})",
                    )
                )
        with c2:
            with st.container(border=True):
                st.subheader("Highest-profit products")
                prof_df = pd.DataFrame(insights.get("highest_profit", []))
                st.plotly_chart(
                    bar_chart(
                        prof_df.sort_values("profit", ascending=True),
                        x="product_name",
                        y="profit",
                        horizontal=True,
                        y_title=f"Profit ({sym})",
                    )
                )

        c3, c4 = st.columns(2)
        with c3:
            with st.container(border=True):
                st.subheader("Best-selling vs worst-selling (units)")
                best_df = pd.DataFrame(insights.get("best_selling", []))
                worst_df = pd.DataFrame(insights.get("worst_selling", []))
                sub_t1, sub_t2 = st.tabs(["Best selling", "Worst selling"])
                with sub_t1:
                    st.dataframe(best_df[["product_name", "category", "units_sold", "revenue", "growth_pct"]], hide_index=True)
                with sub_t2:
                    st.dataframe(worst_df[["product_name", "category", "units_sold", "revenue", "growth_pct"]], hide_index=True)

        with c4:
            with st.container(border=True):
                st.subheader("Revenue vs profit margin comparison")
                fig = px.scatter(
                    p_df,
                    x="revenue",
                    y="profit_margin_pct",
                    size="units_sold",
                    color="category",
                    hover_name="product_name",
                    color_discrete_sequence=PLOTLY_PALETTE,
                )
                fig.update_layout(
                    height=340,
                    paper_bgcolor="rgba(0,0,0,0)",
                    plot_bgcolor="rgba(0,0,0,0)",
                    xaxis_title=f"Revenue ({sym})",
                    yaxis_title="Profit margin (%)",
                )
                st.plotly_chart(fig)

        trends_df = pd.DataFrame(insights.get("monthly_product_trends", []))
        if not trends_df.empty:
            with st.container(border=True):
                st.subheader("Monthly product revenue trends (top products)")
                fig_tr = px.line(
                    trends_df,
                    x="month",
                    y="revenue",
                    color="product_name",
                    markers=True,
                    color_discrete_sequence=PLOTLY_PALETTE,
                )
                fig_tr.update_layout(
                    height=370,
                    paper_bgcolor="rgba(0,0,0,0)",
                    plot_bgcolor="rgba(0,0,0,0)",
                    xaxis_title="Month",
                    yaxis_title=f"Revenue ({sym})",
                )
                st.plotly_chart(fig_tr)

        with st.container(border=True):
            st.subheader("Category performance matrix")
            cat_df = pd.DataFrame(insights.get("category_summary", []))
            st.dataframe(
                cat_df,
                hide_index=True,
                column_config={
                    "category": "Category",
                    "product_count": "SKUs",
                    "units_sold": st.column_config.NumberColumn("Units sold", format="%.0f"),
                    "revenue": st.column_config.NumberColumn("Revenue", format=f"{sym}%.2f"),
                    "profit": st.column_config.NumberColumn("Profit", format=f"{sym}%.2f"),
                    "profit_margin_pct": st.column_config.NumberColumn("Margin %", format="%.1f%%"),
                },
            )

with tab_catalog:
    with st.container(border=True):
        st.subheader("Product catalog")
        if catalog:
            cat_tbl = pd.DataFrame(catalog)
            st.dataframe(
                cat_tbl[
                    [
                        "product_id",
                        "product_name",
                        "category",
                        "purchase_price",
                        "selling_price",
                        "current_stock",
                        "minimum_stock",
                        "lead_time",
                        "supplier",
                    ]
                ],
                hide_index=True,
            )

    col_add, col_del = st.columns([1.4, 1])
    with col_add:
        with st.container(border=True):
            st.subheader("Add new product")
            with st.form("add_product_form"):
                a1, a2 = st.columns(2)
                with a1:
                    p_id = st.text_input("Product ID / SKU", placeholder="SKU-901")
                    p_name = st.text_input("Product name", placeholder="Matcha Green Tea 250g")
                    p_cat = st.text_input("Category", value="Beverages")
                    p_sup = st.text_input("Supplier", placeholder="TeaLeaf Co.")
                with a2:
                    p_cost = st.number_input("Purchase price", min_value=0.0, value=4.50)
                    p_sell = st.number_input("Selling price", min_value=0.0, value=9.99)
                    p_stock = st.number_input("Current stock", min_value=0.0, value=40.0)
                    p_min = st.number_input("Minimum stock", min_value=0.0, value=15.0)
                p_lead = st.number_input("Lead time (days)", min_value=1, value=5)
                if st.form_submit_button("Create product", type="primary"):
                    if not p_id.strip() or not p_name.strip():
                        st.error("Product ID and Name are required.")
                    else:
                        try:
                            api_request(
                                "/products",
                                method="POST",
                                params={"business_id": business_id},
                                json_body={
                                    "product_id": p_id.strip(),
                                    "product_name": p_name.strip(),
                                    "category": p_cat.strip() or "Uncategorized",
                                    "purchase_price": p_cost,
                                    "selling_price": p_sell,
                                    "current_stock": p_stock,
                                    "minimum_stock": p_min,
                                    "lead_time": int(p_lead),
                                    "supplier": p_sup.strip() or None,
                                },
                            )
                            st.success(f"Product {p_id} added.")
                            st.rerun()
                        except ApiError as exc:
                            st.error(str(exc))

    with col_del:
        with st.container(border=True):
            st.subheader("Remove product")
            if catalog:
                del_sku = st.selectbox(
                    "Select SKU to delete",
                    options=[p["product_id"] for p in catalog],
                    key="del_sku_select",
                )
                if st.button("Delete selected product", icon=":material/delete:", type="secondary"):
                    try:
                        api_request(
                            f"/products/{del_sku}",
                            method="DELETE",
                            params={"business_id": business_id},
                        )
                        st.success(f"Deleted {del_sku}.")
                        st.rerun()
                    except ApiError as exc:
                        st.error(str(exc))
            else:
                st.caption("No products in catalog.")
