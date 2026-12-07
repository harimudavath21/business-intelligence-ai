"""Product catalog CRUD and product insights routes."""

from __future__ import annotations

from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from backend.dependencies import get_verified_business
from backend.schemas.product import ProductCreate, ProductOut, ProductUpdate
from backend.services.analytics_service import compute_product_insights
from database.connection import get_db
from database.models import Business, Product

router = APIRouter(prefix="/products", tags=["Products"])


def _find_product(db: Session, business_id: int, product_identifier: str) -> Product | None:
    prod = (
        db.query(Product)
        .filter(
            Product.business_id == business_id,
            Product.product_id == product_identifier,
        )
        .first()
    )
    if prod is None and product_identifier.isdigit():
        prod = (
            db.query(Product)
            .filter(
                Product.business_id == business_id,
                Product.id == int(product_identifier),
            )
            .first()
        )
    return prod


@router.get("", response_model=list[ProductOut])
def list_products(
    business: Business = Depends(get_verified_business),
    db: Session = Depends(get_db),
):
    """List all products for the verified business."""
    return (
        db.query(Product)
        .filter(Product.business_id == business.id)
        .order_by(Product.product_name.asc())
        .all()
    )


@router.get("/insights")
def product_insights(
    start_date: date | None = Query(default=None),
    end_date: date | None = Query(default=None),
    business: Business = Depends(get_verified_business),
    db: Session = Depends(get_db),
):
    """Return best/worst selling, highest revenue/profit, category, and demand insights."""
    return compute_product_insights(
        db=db,
        business=business,
        start_date=start_date,
        end_date=end_date,
    )


@router.post("", response_model=ProductOut, status_code=status.HTTP_201_CREATED)
def create_product(
    payload: ProductCreate,
    business: Business = Depends(get_verified_business),
    db: Session = Depends(get_db),
):
    """Create a product inside the verified business catalog."""
    existing = _find_product(db, business.id, payload.product_id.strip())
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Product '{payload.product_id}' already exists in this business.",
        )

    prod = Product(
        business_id=business.id,
        product_id=payload.product_id.strip(),
        product_name=payload.product_name.strip(),
        category=payload.category.strip(),
        purchase_price=payload.purchase_price,
        selling_price=payload.selling_price,
        current_stock=payload.current_stock,
        minimum_stock=payload.minimum_stock,
        maximum_stock=max(payload.maximum_stock, payload.minimum_stock),
        supplier=payload.supplier.strip() if payload.supplier else None,
        lead_time=payload.lead_time,
    )
    db.add(prod)
    db.commit()
    db.refresh(prod)
    return prod


@router.put("/{product_id}", response_model=ProductOut)
def update_product(
    product_id: str,
    payload: ProductUpdate,
    business: Business = Depends(get_verified_business),
    db: Session = Depends(get_db),
):
    """Update a product belonging strictly to the verified business."""
    prod = _find_product(db, business.id, product_id)
    if prod is None:
        raise HTTPException(status_code=404, detail="Product not found.")

    update_data = payload.model_dump(exclude_unset=True)
    for field, val in update_data.items():
        setattr(prod, field, val.strip() if isinstance(val, str) else val)

    db.commit()
    db.refresh(prod)
    return prod


@router.delete("/{product_id}", status_code=status.HTTP_200_OK)
def delete_product(
    product_id: str,
    business: Business = Depends(get_verified_business),
    db: Session = Depends(get_db),
):
    """Delete a product belonging strictly to the verified business."""
    prod = _find_product(db, business.id, product_id)
    if prod is None:
        raise HTTPException(status_code=404, detail="Product not found.")

    db.delete(prod)
    db.commit()
    return {"deleted": True, "product_id": prod.product_id}
