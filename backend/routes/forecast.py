"""Sales forecasting, product demand forecasting, and ML evaluation routes."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from backend.dependencies import get_verified_business
from backend.services.forecast_service import (
    get_demand_forecast_service,
    get_model_evaluation_service,
    get_sales_forecast_service,
)
from database.connection import get_db
from database.models import Business

router = APIRouter(prefix="/forecast", tags=["Forecasting"])


@router.get("/sales")
def forecast_sales(
    horizon_days: int = Query(default=30, ge=7, le=90),
    retrain: bool = Query(default=False),
    business: Business = Depends(get_verified_business),
    db: Session = Depends(get_db),
):
    """Return 7-day/30-day/monthly sales forecasts, weekday patterns, and high/low days."""
    return get_sales_forecast_service(
        db=db,
        business=business,
        horizon_days=horizon_days,
        force_retrain=retrain,
    )


@router.get("/demand")
def forecast_demand(
    horizon_days: int = Query(default=30, ge=7, le=90),
    business: Business = Depends(get_verified_business),
    db: Session = Depends(get_db),
):
    """Return product-wise and category-wise 7-day and 30-day demand predictions."""
    return get_demand_forecast_service(
        db=db,
        business=business,
        horizon_days=horizon_days,
    )


@router.get("/evaluation")
def forecast_evaluation(
    retrain: bool = Query(default=False),
    business: Business = Depends(get_verified_business),
    db: Session = Depends(get_db),
):
    """Return chronological train/val/test evaluation metrics across candidate models."""
    return get_model_evaluation_service(
        db=db,
        business=business,
        retrain=retrain,
    )


@router.post("/retrain")
def retrain_models(
    business: Business = Depends(get_verified_business),
    db: Session = Depends(get_db),
):
    """Explicitly retrain and benchmark forecasting models on latest business data."""
    return get_model_evaluation_service(
        db=db,
        business=business,
        retrain=True,
    )
