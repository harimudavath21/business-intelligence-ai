"""Product CRUD schemas."""

from __future__ import annotations

from pydantic import BaseModel, Field


class ProductCreate(BaseModel):
    product_id: str = Field(..., min_length=1, max_length=64)
    product_name: str = Field(..., min_length=1, max_length=200)
    category: str = Field(default="Uncategorized", max_length=100)
    purchase_price: float = Field(default=0.0, ge=0.0)
    selling_price: float = Field(..., ge=0.0)
    current_stock: float = Field(default=0.0, ge=0.0)
    minimum_stock: float = Field(default=10.0, ge=0.0)
    maximum_stock: float = Field(default=500.0, ge=0.0)
    supplier: str | None = Field(default=None, max_length=150)
    lead_time: int = Field(default=7, ge=1, le=180)


class ProductUpdate(BaseModel):
    product_name: str | None = Field(default=None, min_length=1, max_length=200)
    category: str | None = Field(default=None, max_length=100)
    purchase_price: float | None = Field(default=None, ge=0.0)
    selling_price: float | None = Field(default=None, ge=0.0)
    current_stock: float | None = Field(default=None, ge=0.0)
    minimum_stock: float | None = Field(default=None, ge=0.0)
    maximum_stock: float | None = Field(default=None, ge=0.0)
    supplier: str | None = Field(default=None, max_length=150)
    lead_time: int | None = Field(default=None, ge=1, le=180)


class ProductOut(BaseModel):
    id: int
    business_id: int
    product_id: str
    product_name: str
    category: str
    purchase_price: float
    selling_price: float
    current_stock: float
    minimum_stock: float
    maximum_stock: float
    supplier: str | None
    lead_time: int
    is_sample: bool

    model_config = {"from_attributes": True}
