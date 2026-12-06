from datetime import datetime, timezone
import os

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.orm import Session

from backend.database import get_db
from backend.dependencies import get_current_user
from database.models import (
    User,
    Business,
    Inventory,
    Notification,
    NotificationSettings,
)
from ml.notification_channels import (
    send_email,
    send_sms,
    send_whatsapp,
)
router = APIRouter(
    prefix="/inventory",
    tags=["Inventory Management"],
)


class InventoryCreateRequest(BaseModel):
    model_config = ConfigDict(extra="ignore")

    product_id: str = Field(min_length=1, max_length=100)
    product_name: str | None = Field(default=None, max_length=250)
    current_stock: float = Field(ge=0)


class InventoryResponse(BaseModel):
    id: int
    business_id: int
    product_id: str
    product_name: str | None
    current_stock: float
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


def verify_business_ownership(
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


def send_stock_alerts(
    db: Session,
    current_user: User,
    business: Business,
    cleaned_records: dict,
):
    provider_results = []
    settings = db.query(NotificationSettings).filter(
        NotificationSettings.business_id == business.id
    ).first()

    low_stock_threshold = (
        float(settings.low_stock_threshold)
        if settings else float(os.getenv("LOW_STOCK_THRESHOLD", "10"))
    )

    for product_id, values in cleaned_records.items():
        stock = float(values["current_stock"])
        product_name = values["product_name"] or product_id

        if stock <= 0:
            severity = "Critical"
            title = f"Out of stock: {product_name}"
            message = (
                f"{business.business_name} has no remaining stock "
                f"for {product_name} ({product_id})."
            )
        elif stock <= low_stock_threshold:
            severity = "High"
            title = f"Low stock: {product_name}"
            message = (
                f"{business.business_name} has only {stock:g} units "
                f"remaining for {product_name} ({product_id})."
            )
        else:
            continue

        existing = db.query(Notification).filter(
            Notification.user_id == current_user.id,
            Notification.business_id == business.id,
            Notification.title == title,
            Notification.message == message,
        ).first()

        should_send = existing is None
        if should_send:
            db.add(Notification(
                user_id=current_user.id,
                business_id=business.id,
                title=title,
                message=message,
                category="Inventory",
                severity=severity,
                is_read=False,
            ))

        email_enabled = settings.email_enabled if settings else True
        if should_send and email_enabled:
            try:
                notification_email = (
                    settings.notification_email
                    if settings and settings.notification_email
                    else os.getenv("NOTIFICATION_EMAIL", current_user.email)
                )
                email_result = send_email(
                    notification_email,
                    title,
                    message,
                )
            except Exception as exc:
                email_result = (False, f"Email delivery failed: {exc}")
            provider_results.append(("Email", email_result))

        sms_enabled = settings.sms_enabled if settings else False
        sms_phone = (
            settings.sms_recipient_phone
            if settings and settings.sms_recipient_phone
            else os.getenv("SMS_RECIPIENT_PHONE")
        )
        if should_send and sms_enabled and sms_phone:
            try:
                sms_result = send_sms(sms_phone, f"{title}. {message}")
            except Exception as exc:
                sms_result = (False, f"SMS delivery failed: {exc}")
            provider_results.append(("SMS", sms_result))

        whatsapp_enabled = settings.whatsapp_enabled if settings else False
        whatsapp_phone = (
            settings.whatsapp_recipient_phone
            if settings and settings.whatsapp_recipient_phone
            else os.getenv("WHATSAPP_RECIPIENT_PHONE")
        )
        if should_send and whatsapp_enabled and whatsapp_phone:
            try:
                whatsapp_result = send_whatsapp(
                    whatsapp_phone,
                    f"{title}. {message}",
                )
            except Exception as exc:
                whatsapp_result = (
                    False,
                    f"WhatsApp delivery failed: {exc}",
                )
            provider_results.append(("WhatsApp", whatsapp_result))

    db.commit()
    return provider_results


@router.post("/upload")
def upload_inventory(
    business_id: int = Query(..., gt=0),
    records: list[InventoryCreateRequest] = ...,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if current_user.role != "owner":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only business owners can upload inventory.",
        )

    business = verify_business_ownership(
        business_id,
        current_user,
        db,
    )

    if not records:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No inventory records provided.",
        )

    try:
        cleaned_records = {}

        for record in records:
            product_id = record.product_id.strip()

            if not product_id:
                raise HTTPException(
                    status_code=400,
                    detail="Product ID cannot be empty.",
                )

            if product_id in cleaned_records:
                raise HTTPException(
                    status_code=400,
                    detail=f"Duplicate product ID: {product_id}",
                )

            cleaned_records[product_id] = {
                "product_name": (
                    record.product_name.strip()
                    if record.product_name
                    else None
                ),
                "current_stock": record.current_stock,
            }

        existing_rows = db.query(Inventory).filter(
            Inventory.business_id == business_id
        ).all()

        existing_by_product = {
            item.product_id: item for item in existing_rows
        }

        inserted = 0
        updated = 0
        now = datetime.now(timezone.utc)

        for product_id, values in cleaned_records.items():
            existing = existing_by_product.get(product_id)

            if existing:
                existing.product_name = values["product_name"]
                existing.current_stock = values["current_stock"]
                existing.updated_at = now
                updated += 1
            else:
                db.add(
                    Inventory(
                        business_id=business_id,
                        product_id=product_id,
                        product_name=values["product_name"],
                        current_stock=values["current_stock"],
                        updated_at=now,
                    )
                )
                inserted += 1

        db.commit()
        send_stock_alerts(
            db=db,
            current_user=current_user,
            business=business,
            cleaned_records=cleaned_records,
        )

        return {
            "message": "Inventory saved successfully.",
            "business_id": business_id,
            "total_received": len(records),
            "inserted_records": inserted,
            "updated_records": updated,
        }

    except Exception:
        db.rollback()
        raise


@router.get("", response_model=list[InventoryResponse])
def get_inventory(
    business_id: int = Query(..., gt=0),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    verify_business_ownership(business_id, current_user, db)

    return db.query(Inventory).filter(
        Inventory.business_id == business_id
    ).order_by(
        Inventory.product_id
    ).all()
