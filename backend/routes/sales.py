"""Sales CRUD and granular analytics routes."""

from __future__ import annotations

from datetime import date
from uuid import uuid4

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from backend.dependencies import get_verified_business
from backend.schemas.sales import SaleCreate, SaleOut
from backend.services.analytics_service import compute_sales_analytics
from database.connection import get_db
from database.models import Business, InventoryMovement, Product, Sale

router = APIRouter(prefix="/sales", tags=["Sales"])


@router.get("", response_model=list[SaleOut])
def list_sales(
    start_date: date | None = Query(default=None),
    end_date: date | None = Query(default=None),
    category: str | None = Query(default=None),
    limit: int = Query(default=250, ge=1, le=5000),
    business: Business = Depends(get_verified_business),
    db: Session = Depends(get_db),
):
    """List sales transactions strictly scoped to the verified business."""
    query = db.query(Sale).filter(Sale.business_id == business.id)
    if start_date:
        query = query.filter(Sale.order_date >= start_date)
    if end_date:
        query = query.filter(Sale.order_date <= end_date)
    if category and category.lower() != "all":
        query = query.filter(Sale.category == category)
    return (
        query.order_by(Sale.order_date.desc(), Sale.id.desc())
        .limit(limit)
        .all()
    )


@router.post("", response_model=SaleOut, status_code=status.HTTP_201_CREATED)
def create_sale(
    payload: SaleCreate,
    business: Business = Depends(get_verified_business),
    db: Session = Depends(get_db),
):
    """Record a new sale transaction and deduct product stock if SKU exists."""
    prod = (
        db.query(Product)
        .filter(
            Product.business_id == business.id,
            Product.product_id == payload.product_id.strip(),
        )
        .first()
    )

    cost_price = (
        payload.cost_price
        if payload.cost_price is not None
        else (prod.purchase_price if prod else round(payload.unit_price * 0.6, 2))
    )
    total_amount = round(
        max(0.0, payload.quantity * payload.unit_price - payload.discount), 2
    )
    profit = round(total_amount - (cost_price * payload.quantity), 2)
    tx_id = (
        payload.transaction_id.strip()
        if payload.transaction_id
        else f"TXN-{payload.order_date.strftime('%Y%m%d')}-{uuid4().hex[:6].upper()}"
    )

    if prod is None:
        prod = Product(
            business_id=business.id,
            product_id=payload.product_id.strip(),
            product_name=payload.product_name.strip(),
            category=payload.category.strip(),
            purchase_price=cost_price,
            selling_price=payload.unit_price,
            current_stock=0.0,
            minimum_stock=10.0,
            lead_time=business.default_lead_time_days,
        )
        db.add(prod)
        db.flush()
    else:
        new_stock = max(0.0, prod.current_stock - payload.quantity)
        prod.current_stock = new_stock
        db.add(
            InventoryMovement(
                inventory_id=f"INV-{uuid4().hex[:8].upper()}",
                business_id=business.id,
                product_id=prod.product_id,
                product_name=prod.product_name,
                stock_in=0.0,
                stock_out=payload.quantity,
                available_stock=new_stock,
                transaction_date=payload.order_date,
                notes=f"Sale {tx_id}",
            )
        )

    sale = Sale(
        business_id=business.id,
        transaction_id=tx_id,
        order_date=payload.order_date,
        product_id=payload.product_id.strip(),
        product_ref_id=prod.id,
        product_name=payload.product_name.strip(),
        category=payload.category.strip(),
        quantity=payload.quantity,
        unit_price=payload.unit_price,
        cost_price=cost_price,
        discount=payload.discount,
        total_amount=total_amount,
        profit=profit,
        payment_method=payload.payment_method.strip(),
    )
    db.add(sale)
    db.commit()
    db.refresh(sale)
    return sale


@router.get("/analytics")
def sales_analytics(
    start_date: date | None = Query(default=None),
    end_date: date | None = Query(default=None),
    category: str | None = Query(default=None),
    business: Business = Depends(get_verified_business),
    db: Session = Depends(get_db),
):
    """Return daily, weekly, monthly, yearly, growth, AOV, profit, and segment analytics."""
    return compute_sales_analytics(
        db=db,
        business=business,
        start_date=start_date,
        end_date=end_date,
        category=category,
    )
