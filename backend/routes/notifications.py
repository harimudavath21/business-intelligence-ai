
from datetime import datetime
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.orm import Session

from backend.database import get_db
from backend.dependencies import get_current_user
from database.models import (
    User,
    Business,
    Notification,
    NotificationSettings,
)


router = APIRouter(
    prefix="/notifications",
    tags=["Notifications"],
)


Category = Literal["Sales", "Inventory", "Forecasting", "General"]
Severity = Literal["Critical", "High", "Medium", "Information"]


# ==========================================
# REQUEST AND RESPONSE SCHEMAS
# ==========================================

class NotificationCreateRequest(BaseModel):
    title: str
    message: str
    category: Category = "General"
    severity: Severity = "Information"
    business_id: int | None = None


class NotificationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: int
    business_id: int | None
    title: str
    message: str
    category: str
    severity: str
    is_read: bool
    created_at: datetime


class NotificationSettingsRequest(BaseModel):
    email_enabled: bool = True
    notification_email: str | None = None
    sms_enabled: bool = False
    sms_recipient_phone: str | None = None
    whatsapp_enabled: bool = False
    whatsapp_recipient_phone: str | None = None
    low_stock_threshold: float = Field(default=10, ge=0)


class NotificationSettingsResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    business_id: int
    email_enabled: bool
    notification_email: str | None
    sms_enabled: bool
    sms_recipient_phone: str | None
    whatsapp_enabled: bool
    whatsapp_recipient_phone: str | None
    low_stock_threshold: float


# ==========================================
# BUSINESS OWNERSHIP VALIDATION
# ==========================================

def verify_business_access(
    business_id: int | None,
    current_user: User,
    db: Session,
):
    if business_id is None:
        return

    business = db.query(Business).filter(
        Business.id == business_id,
        Business.owner_id == current_user.id,
    ).first()

    if not business:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Business not found or access denied.",
        )


@router.get(
    "/settings",
    response_model=NotificationSettingsResponse,
)
def get_notification_settings(
    business_id: int = Query(..., gt=0),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    verify_business_access(business_id, current_user, db)
    settings = db.query(NotificationSettings).filter(
        NotificationSettings.business_id == business_id
    ).first()
    if not settings:
        settings = NotificationSettings(
            business_id=business_id,
            email_enabled=True,
            notification_email=current_user.email,
            sms_enabled=False,
            whatsapp_enabled=False,
            low_stock_threshold=10,
        )
        db.add(settings)
        db.commit()
        db.refresh(settings)
    return settings


@router.put(
    "/settings",
    response_model=NotificationSettingsResponse,
)
def update_notification_settings(
    request: NotificationSettingsRequest,
    business_id: int = Query(..., gt=0),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    verify_business_access(business_id, current_user, db)
    settings = db.query(NotificationSettings).filter(
        NotificationSettings.business_id == business_id
    ).first()
    if not settings:
        settings = NotificationSettings(business_id=business_id)
        db.add(settings)

    settings.email_enabled = request.email_enabled
    settings.notification_email = (
        request.notification_email.strip()
        if request.notification_email and request.notification_email.strip()
        else None
    )
    settings.sms_enabled = request.sms_enabled
    settings.sms_recipient_phone = (
        request.sms_recipient_phone.strip()
        if request.sms_recipient_phone and request.sms_recipient_phone.strip()
        else None
    )
    settings.whatsapp_enabled = request.whatsapp_enabled
    settings.whatsapp_recipient_phone = (
        request.whatsapp_recipient_phone.strip()
        if request.whatsapp_recipient_phone and request.whatsapp_recipient_phone.strip()
        else None
    )
    settings.low_stock_threshold = request.low_stock_threshold
    db.commit()
    db.refresh(settings)
    return settings


# ==========================================
# 1. CREATE NOTIFICATION
# ==========================================

@router.post(
    "",
    response_model=NotificationResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_notification(
    request: NotificationCreateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    verify_business_access(request.business_id, current_user, db)

    title = request.title.strip()
    message = request.message.strip()

    if not title or not message:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Title and message cannot be empty.",
        )

    notification = Notification(
        user_id=current_user.id,
        business_id=request.business_id,
        title=title,
        message=message,
        category=request.category,
        severity=request.severity,
        is_read=False,
    )

    db.add(notification)
    db.commit()
    db.refresh(notification)

    return notification


# ==========================================
# 2. LIST NOTIFICATIONS WITH FILTERS
# ==========================================

@router.get(
    "",
    response_model=list[NotificationResponse],
)
def list_notifications(
    unread_only: bool = Query(default=False),
    business_id: int | None = Query(default=None),
    category: Category | None = Query(default=None),
    severity: Severity | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    verify_business_access(business_id, current_user, db)

    query = db.query(Notification).filter(
        Notification.user_id == current_user.id
    )

    if unread_only:
        query = query.filter(Notification.is_read.is_(False))

    if business_id is not None:
        query = query.filter(
            Notification.business_id == business_id
        )

    if category is not None:
        query = query.filter(
            Notification.category == category
        )

    if severity is not None:
        query = query.filter(
            Notification.severity == severity
        )

    return query.order_by(
        Notification.created_at.desc(),
        Notification.id.desc(),
    ).offset(offset).limit(limit).all()


# ==========================================
# 3. GET UNREAD NOTIFICATION COUNT
# ==========================================

@router.get("/unread-count")
def get_unread_count(
    business_id: int | None = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    verify_business_access(business_id, current_user, db)

    query = db.query(Notification).filter(
        Notification.user_id == current_user.id,
        Notification.is_read.is_(False),
    )

    if business_id is not None:
        query = query.filter(
            Notification.business_id == business_id
        )

    return {
        "unread_count": query.count()
    }


# ==========================================
# 4. MARK ONE NOTIFICATION AS READ
# ==========================================

@router.patch("/{notification_id}/read")
def mark_notification_read(
    notification_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    notification = db.query(Notification).filter(
        Notification.id == notification_id,
        Notification.user_id == current_user.id,
    ).first()

    if not notification:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Notification not found.",
        )

    notification.is_read = True
    db.commit()

    return {
        "message": "Notification marked as read.",
        "notification_id": notification_id,
    }


# ==========================================
# 5. MARK ALL NOTIFICATIONS AS READ
# ==========================================

@router.patch("/read-all")
def mark_all_notifications_read(
    business_id: int | None = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    verify_business_access(business_id, current_user, db)

    query = db.query(Notification).filter(
        Notification.user_id == current_user.id,
        Notification.is_read.is_(False),
    )

    if business_id is not None:
        query = query.filter(
            Notification.business_id == business_id
        )

    updated_count = query.update(
        {"is_read": True},
        synchronize_session=False,
    )

    db.commit()

    return {
        "message": "Notifications marked as read.",
        "updated_count": updated_count,
    }
