"""Business tenant management routes."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from backend.dependencies import get_current_user
from backend.schemas.auth import BusinessOut
from backend.schemas.business import BusinessCreateRequest, BusinessUpdateRequest
from config.currencies import resolve_currency
from database.connection import get_db
from database.models import Business, User

router = APIRouter(prefix="/businesses", tags=["Businesses"])


@router.get("", response_model=list[BusinessOut])
def list_businesses(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """List all businesses belonging to the authenticated owner."""
    return (
        db.query(Business)
        .filter(Business.owner_id == current_user.id)
        .order_by(Business.id.asc())
        .all()
    )


@router.post("", response_model=BusinessOut, status_code=status.HTTP_201_CREATED)
def create_business(
    payload: BusinessCreateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Add another independent business under the authenticated owner."""
    resolved_currency = resolve_currency(
        country=payload.country,
        location=payload.location,
        explicit_currency=payload.currency,
    )
    location_value = payload.location.strip()
    if payload.country and payload.country.lower() not in location_value.lower():
        location_value = f"{location_value}, {payload.country.strip()}"

    biz = Business(
        owner_id=current_user.id,
        business_name=payload.business_name.strip(),
        category=payload.category.strip(),
        location=location_value,
        currency=resolved_currency,
        default_lead_time_days=payload.default_lead_time_days,
    )
    db.add(biz)
    db.commit()
    db.refresh(biz)
    return biz


@router.put("/{business_id}", response_model=BusinessOut)
def update_business(
    business_id: int,
    payload: BusinessUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Update business configuration for an owned business."""
    biz = (
        db.query(Business)
        .filter(Business.id == business_id, Business.owner_id == current_user.id)
        .first()
    )
    if biz is None:
        raise HTTPException(status_code=404, detail="Business not found.")

    if payload.business_name is not None:
        biz.business_name = payload.business_name.strip()
    if payload.category is not None:
        biz.category = payload.category.strip()
    if payload.location is not None:
        biz.location = payload.location.strip()
    if payload.country and payload.country.lower() not in biz.location.lower():
        biz.location = f"{biz.location}, {payload.country.strip()}"
    if payload.currency is not None or payload.country is not None:
        biz.currency = resolve_currency(
            country=payload.country,
            location=payload.location or biz.location,
            explicit_currency=payload.currency,
        )
    if payload.default_lead_time_days is not None:
        biz.default_lead_time_days = payload.default_lead_time_days

    db.commit()
    db.refresh(biz)
    return biz
