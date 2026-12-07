"""Inventory status, stock adjustments, and replenishment alert routes."""

from __future__ import annotations

from datetime import date
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from backend.dependencies import get_verified_business
from backend.schemas.sales import InventoryMovementCreate
from backend.services.inventory_service import compute_inventory_intelligence
from database.connection import get_db
from database.models import Business, InventoryMovement, Product

router = APIRouter(prefix="/inventory", tags=["Inventory"])


@router.get("")
def get_inventory(
    lead_time_override: int | None = Query(default=None, ge=1, le=180),
    business: Business = Depends(get_verified_business),
    db: Session = Depends(get_db),
):
    """Return full inventory valuation, turnover, stock levels, and movement history."""
    return compute_inventory_intelligence(
        db=db,
        business=business,
        lead_time_override=lead_time_override,
    )


@router.post("", status_code=status.HTTP_201_CREATED)
def record_inventory_movement(
    payload: InventoryMovementCreate,
    business: Business = Depends(get_verified_business),
    db: Session = Depends(get_db),
):
    """Record a stock-in / stock-out adjustment and update current product stock."""
    prod = (
        db.query(Product)
        .filter(
            Product.business_id == business.id,
            Product.product_id == payload.product_id.strip(),
        )
        .first()
    )
    if prod is None:
        raise HTTPException(
            status_code=404,
            detail=f"Product '{payload.product_id}' not found in your catalog.",
        )

    if payload.available_stock is not None:
        new_stock = payload.available_stock
    else:
        new_stock = max(0.0, prod.current_stock + payload.stock_in - payload.stock_out)

    prod.current_stock = new_stock
    inv_id = (
        payload.inventory_id.strip()
        if payload.inventory_id
        else f"INV-{uuid4().hex[:8].upper()}"
    )
    tx_date = payload.transaction_date or date.today()

    movement = InventoryMovement(
        inventory_id=inv_id,
        business_id=business.id,
        product_id=prod.product_id,
        product_name=payload.product_name or prod.product_name,
        stock_in=payload.stock_in,
        stock_out=payload.stock_out,
        available_stock=new_stock,
        transaction_date=tx_date,
        notes=payload.notes,
    )
    db.add(movement)
    db.commit()
    db.refresh(movement)
    return {
        "inventory_id": movement.inventory_id,
        "product_id": movement.product_id,
        "product_name": movement.product_name,
        "stock_in": movement.stock_in,
        "stock_out": movement.stock_out,
        "available_stock": movement.available_stock,
        "transaction_date": movement.transaction_date.isoformat(),
    }


@router.get("/alerts")
def get_inventory_alerts(
    lead_time_override: int | None = Query(default=None, ge=1, le=180),
    business: Business = Depends(get_verified_business),
    db: Session = Depends(get_db),
):
    """Return low-stock, out-of-stock, overstocked alerts and reorder recommendations."""
    intel = compute_inventory_intelligence(
        db=db,
        business=business,
        lead_time_override=lead_time_override,
    )
    return {
        "summary": intel["summary"],
        "alerts": intel["alerts"],
    }
