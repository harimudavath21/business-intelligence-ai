"""CSV and Excel report download routes."""

from __future__ import annotations

from datetime import date

from fastapi import APIRouter, Depends, Query
from fastapi.responses import Response
from sqlalchemy.orm import Session

from backend.dependencies import get_verified_business
from backend.services.report_service import (
    export_business_summary_excel,
    export_forecast_report,
    export_inventory_report,
    export_product_report,
    export_sales_report,
)
from database.connection import get_db
from database.models import Business

router = APIRouter(prefix="/reports", tags=["Reports"])


def _attachment_response(content: bytes, media_type: str, filename: str) -> Response:
    return Response(
        content=content,
        media_type=media_type,
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.get("/sales")
def download_sales_report(
    format: str = Query(default="csv", pattern="^(csv|xlsx)$"),
    start_date: date | None = Query(default=None),
    end_date: date | None = Query(default=None),
    business: Business = Depends(get_verified_business),
    db: Session = Depends(get_db),
):
    """Download filtered sales transactions in CSV or Excel format."""
    data, media_type, ext = export_sales_report(
        db, business, fmt=format, start_date=start_date, end_date=end_date
    )
    return _attachment_response(data, media_type, f"sales_report_biz_{business.id}.{ext}")


@router.get("/inventory")
def download_inventory_report(
    format: str = Query(default="csv", pattern="^(csv|xlsx)$"),
    business: Business = Depends(get_verified_business),
    db: Session = Depends(get_db),
):
    """Download inventory intelligence & reorder report in CSV or Excel format."""
    data, media_type, ext = export_inventory_report(db, business, fmt=format)
    return _attachment_response(
        data, media_type, f"inventory_report_biz_{business.id}.{ext}"
    )


@router.get("/products")
def download_products_report(
    format: str = Query(default="csv", pattern="^(csv|xlsx)$"),
    start_date: date | None = Query(default=None),
    end_date: date | None = Query(default=None),
    business: Business = Depends(get_verified_business),
    db: Session = Depends(get_db),
):
    """Download product performance & profitability report."""
    data, media_type, ext = export_product_report(
        db, business, fmt=format, start_date=start_date, end_date=end_date
    )
    return _attachment_response(
        data, media_type, f"product_performance_biz_{business.id}.{ext}"
    )


@router.get("/forecast")
def download_forecast_report(
    horizon_days: int = Query(default=30, ge=7, le=90),
    format: str = Query(default="csv", pattern="^(csv|xlsx)$"),
    business: Business = Depends(get_verified_business),
    db: Session = Depends(get_db),
):
    """Download sales forecast report."""
    data, media_type, ext = export_forecast_report(
        db, business, horizon_days=horizon_days, fmt=format
    )
    return _attachment_response(
        data, media_type, f"sales_forecast_biz_{business.id}.{ext}"
    )


@router.get("/summary")
def download_summary_workbook(
    start_date: date | None = Query(default=None),
    end_date: date | None = Query(default=None),
    business: Business = Depends(get_verified_business),
    db: Session = Depends(get_db),
):
    """Download multi-sheet Executive Business Performance Excel workbook."""
    data = export_business_summary_excel(
        db, business, start_date=start_date, end_date=end_date
    )
    return _attachment_response(
        data,
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        f"executive_summary_biz_{business.id}.xlsx",
    )
