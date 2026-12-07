"""Authentication routes: register, login, and current user profile."""

from __future__ import annotations

import logging

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from backend.auth import create_access_token, hash_password, verify_password
from backend.dependencies import get_current_user
from backend.schemas.auth import (
    BusinessOut,
    LoginRequest,
    RegisterRequest,
    TokenResponse,
    UserOut,
)
from config.currencies import resolve_currency
from database.connection import get_db
from database.models import Business, User

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/auth", tags=["Authentication"])


def _serialize_user(user: User, db: Session) -> UserOut:
    businesses = (
        db.query(Business)
        .filter(Business.owner_id == user.id)
        .order_by(Business.id.asc())
        .all()
    )
    return UserOut(
        id=user.id,
        full_name=user.full_name,
        email=user.email,
        phone_number=user.phone_number,
        role=user.role,
        is_active=user.is_active,
        businesses=[BusinessOut.model_validate(b) for b in businesses],
    )


@router.post("/register", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
def register(payload: RegisterRequest, db: Session = Depends(get_db)):
    """Register a new business owner and create their initial isolated business."""
    normalized_email = payload.email.strip().lower()
    existing = db.query(User).filter(User.email == normalized_email).first()
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email address already exists.",
        )

    user = User(
        full_name=payload.full_name.strip(),
        email=normalized_email,
        phone_number=payload.phone_number.strip(),
        password_hash=hash_password(payload.password),
        role="owner",
        is_active=True,
    )
    db.add(user)
    db.flush()

    resolved_currency = resolve_currency(
        country=payload.country,
        location=payload.business_location,
        explicit_currency=payload.currency,
    )
    location_value = payload.business_location.strip()
    if payload.country and payload.country.lower() not in location_value.lower():
        location_value = f"{location_value}, {payload.country.strip()}"

    business = Business(
        owner_id=user.id,
        business_name=payload.business_name.strip(),
        category=payload.business_category.strip(),
        location=location_value,
        currency=resolved_currency,
    )
    db.add(business)
    db.commit()
    db.refresh(user)

    logger.info("Registered new business owner id=%s business_id=%s", user.id, business.id)
    token = create_access_token(
        subject=user.id,
        extra_claims={"role": user.role, "email": user.email},
    )
    return TokenResponse(access_token=token, user=_serialize_user(user, db))


@router.post("/login", response_model=TokenResponse)
def login(payload: LoginRequest, db: Session = Depends(get_db)):
    """Authenticate an owner with email and password and issue a JWT token."""
    normalized_email = payload.email.strip().lower()
    user = db.query(User).filter(User.email == normalized_email).first()
    if user is None or not verify_password(payload.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email address or password.",
        )
    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="User account is inactive.",
        )

    token = create_access_token(
        subject=user.id,
        extra_claims={"role": user.role, "email": user.email},
    )
    return TokenResponse(access_token=token, user=_serialize_user(user, db))


@router.get("/me", response_model=UserOut)
def get_me(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Return authenticated user profile and owned businesses."""
    return _serialize_user(current_user, db)
