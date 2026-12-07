"""Tenant-isolated SQLAlchemy-to-DataFrame data loaders."""

from __future__ import annotations

from datetime import date

import pandas as pd
from sqlalchemy.orm import Session

from database.models import InventoryMovement, Product, Sale


def load_sales_df(
    db: Session,
    business_id: int,
    start_date: date | None = None,
    end_date: date | None = None,
    category: str | None = None,
) -> pd.DataFrame:
    """Load sales records strictly for a single business_id."""
    query = db.query(Sale).filter(Sale.business_id == business_id)
    if start_date is not None:
        query = query.filter(Sale.order_date >= start_date)
    if end_date is not None:
        query = query.filter(Sale.order_date <= end_date)
    if category and category.lower() != "all":
        query = query.filter(Sale.category == category)

    rows = query.order_by(Sale.order_date.asc(), Sale.id.asc()).all()
    if not rows:
        return pd.DataFrame(
            columns=[
                "id",
                "transaction_id",
                "order_date",
                "product_id",
                "product_name",
                "category",
                "quantity",
                "unit_price",
                "cost_price",
                "discount",
                "total_amount",
                "profit",
                "payment_method",
                "is_sample",
            ]
        )

    return pd.DataFrame(
        [
            {
                "id": r.id,
                "transaction_id": r.transaction_id,
                "order_date": r.order_date,
                "product_id": r.product_id,
                "product_name": r.product_name,
                "category": r.category,
                "quantity": float(r.quantity),
                "unit_price": float(r.unit_price),
                "cost_price": float(r.cost_price),
                "discount": float(r.discount),
                "total_amount": float(r.total_amount),
                "profit": float(r.profit),
                "payment_method": r.payment_method,
                "is_sample": bool(r.is_sample),
            }
            for r in rows
        ]
    )


def load_products_df(db: Session, business_id: int) -> pd.DataFrame:
    """Load product catalog strictly for a single business_id."""
    rows = (
        db.query(Product)
        .filter(Product.business_id == business_id)
        .order_by(Product.product_name.asc())
        .all()
    )
    if not rows:
        return pd.DataFrame(
            columns=[
                "id",
                "product_id",
                "product_name",
                "category",
                "purchase_price",
                "selling_price",
                "current_stock",
                "minimum_stock",
                "maximum_stock",
                "supplier",
                "lead_time",
                "is_sample",
            ]
        )

    return pd.DataFrame(
        [
            {
                "id": r.id,
                "product_id": r.product_id,
                "product_name": r.product_name,
                "category": r.category,
                "purchase_price": float(r.purchase_price),
                "selling_price": float(r.selling_price),
                "current_stock": float(r.current_stock),
                "minimum_stock": float(r.minimum_stock),
                "maximum_stock": float(r.maximum_stock),
                "supplier": r.supplier or "",
                "lead_time": int(r.lead_time),
                "is_sample": bool(r.is_sample),
            }
            for r in rows
        ]
    )


def load_inventory_df(db: Session, business_id: int) -> pd.DataFrame:
    """Load inventory movements strictly for a single business_id."""
    rows = (
        db.query(InventoryMovement)
        .filter(InventoryMovement.business_id == business_id)
        .order_by(InventoryMovement.transaction_date.desc(), InventoryMovement.id.desc())
        .all()
    )
    if not rows:
        return pd.DataFrame(
            columns=[
                "id",
                "inventory_id",
                "product_id",
                "product_name",
                "stock_in",
                "stock_out",
                "available_stock",
                "transaction_date",
                "notes",
                "is_sample",
            ]
        )

    return pd.DataFrame(
        [
            {
                "id": r.id,
                "inventory_id": r.inventory_id,
                "product_id": r.product_id,
                "product_name": r.product_name,
                "stock_in": float(r.stock_in),
                "stock_out": float(r.stock_out),
                "available_stock": float(r.available_stock),
                "transaction_date": r.transaction_date,
                "notes": r.notes or "",
                "is_sample": bool(r.is_sample),
            }
            for r in rows
        ]
    )
