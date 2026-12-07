"""Dashboard summary and core revenue breakdown routes."""

from __future__ import annotations

from datetime import date

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from backend.dependencies import get_verified_business
from backend.services.analytics_service import (
    compute_dashboard_summary,
    compute_revenue_breakdown,
)
from database.connection import get_db
from database.models import Business

router = APIRouter(prefix="/dashboard", tags=["Dashboard"])


@router.get("/summary")
def dashboard_summary(
    start_date: date | None = Query(default=None),
    end_date: date | None = Query(default=None),
    category: str | None = Query(default=None),
    business: Business = Depends(get_verified_business),
    db: Session = Depends(get_db),
):
    """Return KPIs, performance comparison, recent orders, alerts, and AI insights."""
    return compute_dashboard_summary(
        db=db,
        business=business,
        start_date=start_date,
        end_date=end_date,
        category=category,
    )


@router.get("/revenue")
def dashboard_revenue(
    start_date: date | None = Query(default=None),
    end_date: date | None = Query(default=None),
    category: str | None = Query(default=None),
    business: Business = Depends(get_verified_business),
    db: Session = Depends(get_db),
):
    """Return daily, monthly, product, category, and weekday revenue charts."""
    return compute_revenue_breakdown(
        db=db,
        business=business,
        start_date=start_date,
        end_date=end_date,
        category=category,
    )
