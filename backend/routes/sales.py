
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.orm import Session, load_only

from backend.database import get_db
from backend.dependencies import get_current_user
from database.models import User, Business, Sale


router = APIRouter(
    prefix="/sales",
    tags=["Sales Management"],
)


# ==========================================
# REQUEST SCHEMA
# ==========================================

class SaleCreateRequest(BaseModel):
    model_config = ConfigDict(extra="ignore")

    store_id: str = Field(min_length=1, max_length=100)
    transaction_id: str = Field(min_length=1, max_length=150)
    date: datetime

    product_id: str = Field(min_length=1, max_length=100)
    product_name: str = Field(min_length=1, max_length=250)
    category: str = Field(min_length=1, max_length=150)

    quantity: float = Field(gt=0)
    unit_price: float = Field(ge=0)
    discount: float = Field(ge=0)
    revenue: float = Field(ge=0)


class SaleResponse(BaseModel):
    id: int
    business_id: int
    store_id: str
    transaction_id: str
    date: datetime
    product_id: str
    product_name: str
    category: str
    quantity: float
    unit_price: float
    discount: float
    revenue: float
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


# ==========================================
# VERIFY BUSINESS OWNERSHIP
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
# 1. BULK UPLOAD SALES
# ==========================================

@router.post("/upload", status_code=status.HTTP_200_OK)
def upload_sales(
    business_id: int = Query(..., gt=0),
    records: list[SaleCreateRequest] = ...,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if current_user.role != "owner":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only business owners can upload sales.",
        )

    get_owned_business(business_id, current_user, db)

    if not records:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No sales records provided.",
        )

    try:
        # Load existing unique keys for this business once.
        existing_rows = db.query(
            Sale.store_id,
            Sale.transaction_id,
            Sale.product_id,
        ).filter(
            Sale.business_id == business_id
        ).all()

        existing_keys = {
            (row.store_id, row.transaction_id, row.product_id)
            for row in existing_rows
        }

        seen_keys = set()
        new_records = []
        duplicate_count = 0

        for record in records:
            store_id = record.store_id.strip()
            transaction_id = record.transaction_id.strip()
            product_id = record.product_id.strip()

            unique_key = (
                store_id,
                transaction_id,
                product_id,
            )

            # Skip duplicates in the database or current upload.
            if unique_key in existing_keys or unique_key in seen_keys:
                duplicate_count += 1
                continue

            seen_keys.add(unique_key)

            new_records.append({
                "business_id": business_id,
                "store_id": store_id,
                "transaction_id": transaction_id,
                "date": record.date,
                "product_id": product_id,
                "product_name": record.product_name.strip(),
                "category": record.category.strip(),
                "quantity": record.quantity,
                "unit_price": record.unit_price,
                "discount": record.discount,
                "revenue": record.revenue,
                "created_at": datetime.now(timezone.utc),
            })

        # Insert all new rows in bulk.
        if new_records:
            db.bulk_insert_mappings(Sale, new_records)

        db.commit()

        return {
            "message": "Sales upload processed successfully.",
            "business_id": business_id,
            "total_received": len(records),
            "inserted_records": len(new_records),
            "duplicate_records_skipped": duplicate_count,
        }

    except Exception:
        db.rollback()
        raise


# ==========================================
# 2. GET SALES RECORDS
# ==========================================

@router.get("", response_model=list[SaleResponse])
def get_sales(
    business_id: int = Query(..., gt=0),
    limit: int = Query(100, ge=1, le=1000),
    offset: int = Query(0, ge=0),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    get_owned_business(business_id, current_user, db)

    return db.query(Sale).filter(
        Sale.business_id == business_id
    ).order_by(
        Sale.date.desc(),
        Sale.id.desc(),
    ).offset(
        offset
    ).limit(
        limit
    ).all()


# ==========================================
# 3. GET SALES SUMMARY
# ==========================================

@router.get("/summary")
def get_sales_summary(
    business_id: int = Query(..., gt=0),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    get_owned_business(business_id, current_user, db)

    from sqlalchemy import func

    summary = db.query(
        func.count(Sale.id).label("total_records"),
        func.coalesce(func.sum(Sale.quantity), 0).label("total_quantity"),
        func.coalesce(func.sum(Sale.revenue), 0).label("total_revenue"),
    ).filter(
        Sale.business_id == business_id
    ).first()

    return {
        "business_id": business_id,
        "total_records": summary.total_records,
        "total_quantity": float(summary.total_quantity),
        "total_revenue": float(summary.total_revenue),
    }
