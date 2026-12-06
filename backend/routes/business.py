
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from backend.database import get_db
from backend.dependencies import get_current_user
from backend.schemas import (
    BusinessCreateRequest,
    BusinessUpdateRequest,
    BusinessResponse,
)
from database.models import User, Business


router = APIRouter(
    prefix="/businesses",
    tags=["Business Management"],
)


# ==========================================
# HELPER: VERIFY BUSINESS OWNERSHIP
# ==========================================

def get_owned_business(
    business_id: int,
    current_user: User,
    db: Session,
):
    business = db.query(Business).filter(
        Business.id == business_id,
        Business.owner_id == current_user.id,
    ).first()

    if not business:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Business not found or access denied.",
        )

    return business


# ==========================================
# 1. CREATE BUSINESS
# ==========================================

@router.post(
    "",
    response_model=BusinessResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_business(
    request: BusinessCreateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if current_user.role != "owner":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only business owners can create businesses.",
        )

    business = Business(
        owner_id=current_user.id,
        business_name=request.business_name.strip(),
        industry=request.industry.strip(),
        business_type=request.business_type.strip(),
        description=request.description.strip()
        if request.description else None,
        country=request.country.strip(),
        state=request.state.strip() if request.state else None,
        city=request.city.strip() if request.city else None,
        currency=request.currency.upper(),
        timezone=request.timezone.strip(),
    )

    try:
        db.add(business)
        db.commit()
        db.refresh(business)

    except Exception:
        db.rollback()
        raise

    return business


# ==========================================
# 2. LIST OWNER'S BUSINESSES
# ==========================================

@router.get(
    "",
    response_model=list[BusinessResponse],
)
def list_businesses(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    businesses = db.query(Business).filter(
        Business.owner_id == current_user.id
    ).order_by(
        Business.id.desc()
    ).all()

    return businesses


# ==========================================
# 3. GET SINGLE BUSINESS
# ==========================================

@router.get(
    "/{business_id}",
    response_model=BusinessResponse,
)
def get_business(
    business_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return get_owned_business(
        business_id,
        current_user,
        db,
    )


# ==========================================
# 4. UPDATE BUSINESS
# ==========================================

@router.put(
    "/{business_id}",
    response_model=BusinessResponse,
)
def update_business(
    business_id: int,
    request: BusinessUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    business = get_owned_business(
        business_id,
        current_user,
        db,
    )

    update_data = request.model_dump(
        exclude_unset=True
    )

    for field, value in update_data.items():

        if isinstance(value, str):
            value = value.strip()

        if field == "currency" and value:
            value = value.upper()

        setattr(business, field, value)

    try:
        db.commit()
        db.refresh(business)

    except Exception:
        db.rollback()
        raise

    return business


# ==========================================
# 5. DELETE BUSINESS
# ==========================================

@router.delete(
    "/{business_id}",
)
def delete_business(
    business_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    business = get_owned_business(
        business_id,
        current_user,
        db,
    )

    db.delete(business)

    try:
        db.commit()

    except Exception:
        db.rollback()
        raise

    return {
        "message": "Business deleted successfully.",
        "business_id": business_id,
    }
