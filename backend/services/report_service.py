"""CSV and Excel report generation service."""

from __future__ import annotations

import io
from datetime import date

import pandas as pd
from sqlalchemy.orm import Session

from backend.services.analytics_service import (
    compute_dashboard_summary,
    compute_product_insights,
    compute_sales_analytics,
)
from backend.services.data_loader import load_sales_df
from backend.services.forecast_service import get_sales_forecast_service
from backend.services.inventory_service import compute_inventory_intelligence
from database.models import Business


def _df_to_bytes(df: pd.DataFrame, fmt: str, sheet_name: str = "Report") -> tuple[bytes, str, str]:
    fmt = fmt.lower().strip()
    if fmt == "xlsx":
        buf = io.BytesIO()
        with pd.ExcelWriter(buf, engine="openpyxl") as writer:
            df.to_excel(writer, index=False, sheet_name=sheet_name[:31])
        return (
            buf.getvalue(),
            "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            "xlsx",
        )
    csv_bytes = df.to_csv(index=False).encode("utf-8")
    return csv_bytes, "text/csv", "csv"


def export_sales_report(
    db: Session,
    business: Business,
    fmt: str = "csv",
    start_date: date | None = None,
    end_date: date | None = None,
) -> tuple[bytes, str, str]:
    """Export filtered sales transactions as CSV or Excel."""
    df = load_sales_df(db, business.id, start_date=start_date, end_date=end_date)
    if not df.empty:
        df = df.drop(columns=["id"], errors="ignore")
    return _df_to_bytes(df, fmt=fmt, sheet_name="Sales Report")


def export_inventory_report(
    db: Session,
    business: Business,
    fmt: str = "csv",
) -> tuple[bytes, str, str]:
    """Export inventory intelligence and reorder recommendations as CSV or Excel."""
    intel = compute_inventory_intelligence(db, business)
    df = pd.DataFrame(intel["items"])
    return _df_to_bytes(df, fmt=fmt, sheet_name="Inventory Report")


def export_product_report(
    db: Session,
    business: Business,
    fmt: str = "csv",
    start_date: date | None = None,
    end_date: date | None = None,
) -> tuple[bytes, str, str]:
    """Export product profitability and performance report as CSV or Excel."""
    insights = compute_product_insights(db, business, start_date=start_date, end_date=end_date)
    df = pd.DataFrame(insights["products"])
    return _df_to_bytes(df, fmt=fmt, sheet_name="Product Performance")


def export_forecast_report(
    db: Session,
    business: Business,
    horizon_days: int = 30,
    fmt: str = "csv",
) -> tuple[bytes, str, str]:
    """Export sales forecast table as CSV or Excel."""
    fc = get_sales_forecast_service(db, business, horizon_days=horizon_days)
    df = pd.DataFrame(fc.get("forecasts", []))
    return _df_to_bytes(df, fmt=fmt, sheet_name="Sales Forecast")


def export_business_summary_excel(
    db: Session,
    business: Business,
    start_date: date | None = None,
    end_date: date | None = None,
) -> bytes:
    """Export multi-sheet executive Excel workbook with KPIs, Sales, Products, and Inventory."""
    summary = compute_dashboard_summary(db, business, start_date=start_date, end_date=end_date)
    analytics = compute_sales_analytics(db, business, start_date=start_date, end_date=end_date)
    products = compute_product_insights(db, business, start_date=start_date, end_date=end_date)
    inventory = compute_inventory_intelligence(db, business)

    kpi_rows = [{"Metric": k, "Value": v} for k, v in summary["kpis"].items()]
    buf = io.BytesIO()
    with pd.ExcelWriter(buf, engine="openpyxl") as writer:
        pd.DataFrame(kpi_rows).to_excel(writer, index=False, sheet_name="Executive KPIs")
        pd.DataFrame(analytics["monthly"]).to_excel(writer, index=False, sheet_name="Monthly Revenue")
        pd.DataFrame(products["products"]).to_excel(writer, index=False, sheet_name="Product Performance")
        pd.DataFrame(inventory["items"]).to_excel(writer, index=False, sheet_name="Inventory Status")
        pd.DataFrame(summary["ai_insights"]).to_excel(writer, index=False, sheet_name="AI Insights")
    return buf.getvalue()
