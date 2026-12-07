"""Sales and inventory Pydantic schemas."""

from __future__ import annotations

from datetime import date

from pydantic import BaseModel, Field


class SaleCreate(BaseModel):
    transaction_id: str | None = Field(default=None, max_length=100)
    order_date: date
    product_id: str = Field(..., min_length=1, max_length=64)
    product_name: str = Field(..., min_length=1, max_length=200)
    category: str = Field(default="Uncategorized", max_length=100)
    quantity: float = Field(..., gt=0.0)
    unit_price: float = Field(..., ge=0.0)
    cost_price: float | None = Field(default=None, ge=0.0)
    discount: float = Field(default=0.0, ge=0.0)
    payment_method: str = Field(default="Card", max_length=60)


class SaleOut(BaseModel):
    id: int
    business_id: int
    transaction_id: str
    order_date: date
    product_id: str
    product_name: str
    category: str
    quantity: float
    unit_price: float
    cost_price: float
    discount: float
    total_amount: float
    profit: float
    payment_method: str
    is_sample: bool

    model_config = {"from_attributes": True}


class InventoryMovementCreate(BaseModel):
    inventory_id: str | None = Field(default=None, max_length=64)
    product_id: str = Field(..., min_length=1, max_length=64)
    product_name: str | None = Field(default=None, max_length=200)
    stock_in: float = Field(default=0.0, ge=0.0)
    stock_out: float = Field(default=0.0, ge=0.0)
    available_stock: float | None = Field(default=None, ge=0.0)
    transaction_date: date | None = None
    notes: str | None = Field(default=None, max_length=255)
