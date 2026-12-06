
from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field


# ==========================================
# AUTHENTICATION SCHEMAS
# ==========================================

class RegisterRequest(BaseModel):
    full_name: str = Field(min_length=2, max_length=150)
    email: str = Field(min_length=5, max_length=255)
    password: str = Field(min_length=8, max_length=128)


class LoginRequest(BaseModel):
    email: str
    password: str


class ForgotPasswordRequest(BaseModel):
    email: str = Field(min_length=5, max_length=255)


class ResetPasswordRequest(BaseModel):
    email: str = Field(min_length=5, max_length=255)
    otp: str = Field(pattern=r"^\d{6}$")
    new_password: str = Field(min_length=8, max_length=128)


class AdminCreateUserRequest(BaseModel):
    full_name: str = Field(min_length=2, max_length=150)
    email: str = Field(min_length=5, max_length=255)
    password: str = Field(min_length=8, max_length=128)


class UserResponse(BaseModel):
    id: int
    full_name: str
    email: str
    role: str
    is_active: bool
    created_at: datetime


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserResponse


# ==========================================
# BUSINESS MANAGEMENT SCHEMAS
# ==========================================

class BusinessCreateRequest(BaseModel):
    business_name: str = Field(min_length=2, max_length=200)
    industry: str = Field(min_length=2, max_length=100)
    business_type: str = Field(min_length=2, max_length=50)

    description: Optional[str] = Field(
        default=None,
        max_length=2000
    )

    country: str = Field(min_length=2, max_length=100)
    state: Optional[str] = Field(default=None, max_length=100)
    city: Optional[str] = Field(default=None, max_length=100)

    currency: str = Field(default="INR", min_length=3, max_length=10)
    timezone: str = Field(default="Asia/Kolkata", max_length=100)


class BusinessUpdateRequest(BaseModel):
    business_name: Optional[str] = Field(
        default=None,
        min_length=2,
        max_length=200
    )

    industry: Optional[str] = Field(
        default=None,
        min_length=2,
        max_length=100
    )

    business_type: Optional[str] = Field(
        default=None,
        min_length=2,
        max_length=50
    )

    description: Optional[str] = Field(
        default=None,
        max_length=2000
    )

    country: Optional[str] = Field(
        default=None,
        min_length=2,
        max_length=100
    )

    state: Optional[str] = Field(
        default=None,
        max_length=100
    )

    city: Optional[str] = Field(
        default=None,
        max_length=100
    )

    currency: Optional[str] = Field(
        default=None,
        min_length=3,
        max_length=10
    )

    timezone: Optional[str] = Field(
        default=None,
        max_length=100
    )


class BusinessResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    owner_id: int

    business_name: str
    industry: str
    business_type: str

    description: Optional[str] = None

    country: str
    state: Optional[str] = None
    city: Optional[str] = None

    currency: str
    timezone: str

    is_active: bool

    created_at: datetime
    updated_at: datetime

