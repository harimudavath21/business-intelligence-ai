"""Business profile schemas."""

from __future__ import annotations

from pydantic import BaseModel, Field


class BusinessCreateRequest(BaseModel):
    business_name: str = Field(..., min_length=2, max_length=200)
    category: str = Field(..., min_length=2, max_length=100)
    location: str = Field(..., min_length=2, max_length=200)
    country: str | None = Field(default=None, max_length=100)
    currency: str | None = Field(default=None, max_length=10)
    default_lead_time_days: int = Field(default=7, ge=1, le=180)


class BusinessUpdateRequest(BaseModel):
    business_name: str | None = Field(default=None, min_length=2, max_length=200)
    category: str | None = Field(default=None, min_length=2, max_length=100)
    location: str | None = Field(default=None, min_length=2, max_length=200)
    country: str | None = Field(default=None, max_length=100)
    currency: str | None = Field(default=None, max_length=10)
    default_lead_time_days: int | None = Field(default=None, ge=1, le=180)
