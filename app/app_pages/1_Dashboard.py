import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT_DIR))

import pandas as pd
import plotly.express as px
import streamlit as st

from app.auth_ui import require_login
from ml.industry_intelligence import build_industry_recommendations


st.set_page_config(
    page_title="Business Dashboard",
    page_icon=":material/analytics:",
    layout="wide",
)

require_login()

selected_business = st.session_state.get("selected_business")
business_id = st.session_state.get("selected_business_id")

if not selected_business or not business_id:
    st.warning("Please select a business from the Main page.")
    st.stop()

st.title(
    "Business overview",
    icon=":material/analytics:",
)
st.caption(
    f"{selected_business['business_name']}  ·  "
    f"{selected_business.get('industry', 'Business')}  ·  "
    f"{selected_business.get('city') or 'Location not set'}"
)

sales_df = st.session_state.get("sales_df")
sales_business_id = st.session_state.get("sales_business_id")

if sales_df is None or sales_df.empty or sales_business_id != business_id:
    st.info("Upload a sales file on the Main page to populate this dashboard.")
    st.stop()

df = sales_df.copy()
df["date"] = pd.to_datetime(df["date"], errors="coerce")
df["revenue"] = pd.to_numeric(df["revenue"], errors="coerce")
df["quantity"] = pd.to_numeric(df["quantity"], errors="coerce")
df = df.dropna(subset=["date", "revenue", "quantity"])

currency = selected_business.get("currency", "INR")
df["date_only"] = df["date"].dt.normalize()

min_date = df["date_only"].min().date()
max_date = df["date_only"].max().date()

with st.sidebar:
    st.subheader("Dashboard filters")
    date_range = st.date_input(
        "Reporting period",
        value=(min_date, max_date),
        min_value=min_date,
        max_value=max_date,
    )

if isinstance(date_range, tuple) and len(date_range) == 2:
    start_date, end_date = date_range
else:
    start_date, end_date = min_date, max_date

filtered_df = df[
    (df["date_only"].dt.date >= start_date)
    & (df["date_only"].dt.date <= end_date)
].copy()

if filtered_df.empty:
    st.warning("No sales records are available for this reporting period.")
    st.stop()

total_revenue = filtered_df["revenue"].sum()
total_units = filtered_df["quantity"].sum()
total_orders = (
    filtered_df["transaction_id"].nunique()
    if "transaction_id" in filtered_df
    else len(filtered_df)
)
total_products = (
    filtered_df["product_id"].nunique()
    if "product_id" in filtered_df
    else filtered_df["product_name"].nunique()
    if "product_name" in filtered_df
    else 0
)
average_order_value = total_revenue / total_orders if total_orders else 0

daily = (
    filtered_df.groupby("date_only", as_index=False)["revenue"]
    .sum()
    .sort_values("date_only")
)
revenue_spark = daily["revenue"].tail(14).tolist()

period_days = max((end_date - start_date).days + 1, 1)
comparison_start = pd.Timestamp(start_date) - pd.Timedelta(days=period_days)
comparison_end = pd.Timestamp(start_date) - pd.Timedelta(days=1)
comparison_df = df[
    (df["date_only"] >= comparison_start)
    & (df["date_only"] <= comparison_end)
]

def growth_label(current, previous):
    if previous == 0:
        return None
    change = (current - previous) / previous * 100
    return f"{change:+.1f}%"

previous_revenue = comparison_df["revenue"].sum()
revenue_growth = growth_label(total_revenue, previous_revenue)

with st.container(horizontal=True):
    st.metric(
        "Revenue",
        f"{currency} {total_revenue:,.2f}",
        revenue_growth,
        border=True,
        chart_data=revenue_spark,
        chart_type="area",
    )
    st.metric(
        "Average order",
        f"{currency} {average_order_value:,.2f}",
        border=True,
    )
    st.metric("Orders", f"{total_orders:,}", border=True)
    st.metric("Units sold", f"{total_units:,.0f}", border=True)
    st.metric("Products", f"{total_products:,}", border=True)

col1, col2 = st.columns([1.65, 1])

daily["revenue"] = pd.to_numeric(daily["revenue"], errors="coerce")
with col1:
    with st.container(border=True):
        st.subheader("Revenue trend", icon=":material/show_chart:")
        trend = px.area(
            daily,
            x="date_only",
            y="revenue",
            markers=True,
            labels={
                "date_only": "Date",
                "revenue": f"Revenue ({currency})",
            },
        )
        trend.update_traces(
            line_color="#2563eb",
            fillcolor="rgba(37, 99, 235, 0.12)",
            hovertemplate="%{x|%b %d, %Y}<br>%{y:,.2f}<extra></extra>",
        )
        trend.update_layout(
            hovermode="x unified",
            margin=dict(l=10, r=10, t=20, b=10),
            height=340,
        )
        st.plotly_chart(trend, width="stretch")

with col2:
    with st.container(border=True):
        st.subheader("Revenue mix", icon=":material/pie_chart:")
        if "category" in filtered_df:
            category = (
                filtered_df.groupby("category", as_index=False)["revenue"]
                .sum()
                .sort_values("revenue", ascending=False)
            )
            if not category.empty:
                mix = px.donut(
                    category,
                    names="category",
                    values="revenue",
                    hole=0.68,
                    color_discrete_sequence=[
                        "#2563eb",
                        "#14b8a6",
                        "#f59e0b",
                        "#8b5cf6",
                        "#ef4444",
                        "#64748b",
                    ],
                )
                mix.update_traces(
                    textposition="outside",
                    textinfo="percent",
                    hovertemplate="%{label}<br>%{value:,.2f}<br>%{percent}<extra></extra>",
                )
                mix.update_layout(
                    showlegend=True,
                    legend=dict(orientation="h", y=-0.12),
                    margin=dict(l=10, r=10, t=10, b=10),
                    height=340,
                )
                mix.add_annotation(
                    text=f"{currency}<br>{total_revenue:,.0f}",
                    x=0.5,
                    y=0.5,
                    showarrow=False,
                    font=dict(size=16),
                )
                st.plotly_chart(mix, width="stretch")
        else:
            st.caption("Category information is not available.")

st.subheader("Top products", icon=":material/inventory_2:")
if "product_name" in filtered_df:
    top_products = (
        filtered_df.groupby("product_name", as_index=False)
        .agg(revenue=("revenue", "sum"), quantity=("quantity", "sum"))
        .sort_values("revenue", ascending=True)
        .tail(10)
    )
    with st.container(border=True):
        chart_col, table_col = st.columns([1.25, 1])
        with chart_col:
            product_chart = px.bar(
                top_products,
                x="revenue",
                y="product_name",
                orientation="h",
                labels={
                    "revenue": f"Revenue ({currency})",
                    "product_name": "",
                },
                color="revenue",
                color_continuous_scale=[
                    "#bfdbfe",
                    "#2563eb",
                ],
            )
            product_chart.update_layout(
                coloraxis_showscale=False,
                margin=dict(l=10, r=10, t=10, b=10),
                height=380,
                yaxis=dict(autorange="reversed"),
            )
            product_chart.update_traces(
                hovertemplate="%{y}<br>%{x:,.2f}<extra></extra>",
            )
            st.plotly_chart(product_chart, width="stretch")
        with table_col:
            display_products = top_products.sort_values(
                "revenue",
                ascending=False,
            )
            st.dataframe(
                display_products,
                hide_index=True,
                height=380,
                column_config={
                    "product_name": st.column_config.TextColumn("Product"),
                    "revenue": st.column_config.NumberColumn(
                        f"Revenue ({currency})",
                        format="%.2f",
                    ),
                    "quantity": st.column_config.NumberColumn(
                        "Units",
                        format="%d",
                    ),
                },
            )
else:
    st.info("Product names are not available in this dataset.")

inventory_report = st.session_state.get("inventory_report")
recommendations = build_industry_recommendations(
    selected_business.get("industry"),
    selected_business.get("business_type"),
    inventory_report,
)

st.subheader("Recommended actions", icon=":material/lightbulb:")
if recommendations:
    recommendation_columns = st.columns(
        min(len(recommendations), 3),
    )
    for index, recommendation in enumerate(recommendations):
        with recommendation_columns[index % len(recommendation_columns)]:
            with st.container(border=True):
                st.markdown(
                    f"**{index + 1:02d}**  "
                    f":blue-badge[Priority]"
                )
                st.write(recommendation)
