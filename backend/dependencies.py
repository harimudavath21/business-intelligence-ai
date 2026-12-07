"""FastAPI authentication and multi-tenant authorization dependencies."""

from __future__ import annotations

import jwt
from fastapi import Depends, HTTPException, Query, status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.orm import Session

from backend.auth import decode_access_token
from database.connection import get_db
from database.models import Business, User

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/auth/login")


def get_current_user(
    token: str = Depends(oauth2_scheme),
    db: Session = Depends(get_db),
) -> User:
    """Resolve authenticated user from Bearer JWT token."""
    credentials_exc = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Invalid or expired authentication credentials.",
        headers={"WWW-Authenticate": "Bearer"},
    )
    try:
        payload = decode_access_token(token)
        user_id_raw = payload.get("sub")
        if not user_id_raw:
            raise credentials_exc
        user_id = int(user_id_raw)
    except (jwt.PyJWTError, ValueError):
        raise credentials_exc

    user = db.query(User).filter(User.id == user_id).first()
    if user is None or not user.is_active:
        raise credentials_exc
    return user


def get_verified_business(
    business_id: int | None = Query(default=None, description="Tenant business ID"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Business:
    """Enforce strict business-level isolation for the authenticated owner."""
    if business_id is not None:
        business = (
            db.query(Business)
            .filter(
                Business.id == business_id,
                Business.owner_id == current_user.id,
            )
            .first()
        )
        if business is None:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Access denied: business not found or does not belong to your account.",
            )
        return business

    business = (
        db.query(Business)
        .filter(Business.owner_id == current_user.id)
        .order_by(Business.id.asc())
        .first()
    )
    if business is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No business profile found for this user.",
        )
    return business
