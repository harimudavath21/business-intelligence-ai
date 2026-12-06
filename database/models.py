
from datetime import datetime, timezone

from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
    Float,
    UniqueConstraint,
)
from sqlalchemy.orm import relationship

from backend.database import Base


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)

    full_name = Column(String(150), nullable=False)

    email = Column(
        String(255),
        unique=True,
        index=True,
        nullable=False,
    )

    password_hash = Column(String(500), nullable=False)

    role = Column(
        String(30),
        nullable=False,
        default="owner",
    )

    is_active = Column(
        Boolean,
        nullable=False,
        default=True,
    )

    created_at = Column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    # One owner can manage multiple businesses.
    businesses = relationship(
        "Business",
        back_populates="owner",
        cascade="all, delete-orphan",
    )
    password_reset_otp = relationship(
        "PasswordResetOTP",
        back_populates="user",
        cascade="all, delete-orphan",
        uselist=False,
    )


class PasswordResetOTP(Base):
    __tablename__ = "password_reset_otps"

    user_id = Column(
        Integer,
        ForeignKey("users.id", ondelete="CASCADE"),
        primary_key=True,
    )
    code_hash = Column(String(64), nullable=False)
    created_at = Column(
        DateTime(timezone=True),
        nullable=False,
    )
    expires_at = Column(
        DateTime(timezone=True),
        nullable=False,
    )
    failed_attempts = Column(Integer, nullable=False, default=0)

    user = relationship(
        "User",
        back_populates="password_reset_otp",
    )


class Business(Base):
    __tablename__ = "businesses"

    id = Column(Integer, primary_key=True, index=True)

    # Business owner
    owner_id = Column(
        Integer,
        ForeignKey("users.id"),
        nullable=False,
        index=True,
    )

    # Basic business information
    business_name = Column(
        String(200),
        nullable=False,
    )

    industry = Column(
        String(100),
        nullable=False,
    )

    business_type = Column(
        String(50),
        nullable=False,
    )

    description = Column(Text, nullable=True)

    # Business location
    country = Column(String(100), nullable=False)
    state = Column(String(100), nullable=True)
    city = Column(String(100), nullable=True)

    # Business configuration
    currency = Column(
        String(10),
        nullable=False,
        default="INR",
    )

    timezone = Column(
        String(100),
        nullable=False,
        default="Asia/Kolkata",
    )

    is_active = Column(
        Boolean,
        nullable=False,
        default=True,
    )

    created_at = Column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    updated_at = Column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    # Relationship to owner
    owner = relationship(
        "User",
        back_populates="businesses",
    )


class Notification(Base):
    __tablename__ = "notifications"

    id = Column(Integer, primary_key=True, index=True)

    # Notification belongs to an authenticated business owner.
    user_id = Column(
        Integer,
        ForeignKey("users.id"),
        nullable=False,
        index=True,
    )

    # Notification may belong to a particular business.
    business_id = Column(
        Integer,
        ForeignKey("businesses.id"),
        nullable=True,
        index=True,
    )

    title = Column(
        String(200),
        nullable=False,
    )

    message = Column(
        Text,
        nullable=False,
    )

    category = Column(
        String(50),
        nullable=False,
        default="General",
    )

    severity = Column(
        String(30),
        nullable=False,
        default="Information",
    )

    is_read = Column(
        Boolean,
        nullable=False,
        default=False,
        index=True,
    )

    created_at = Column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )


class Sale(Base):
    __tablename__ = "sales"

    id = Column(Integer, primary_key=True, index=True)

    # Every sales record belongs to a registered business.
    business_id = Column(
        Integer,
        ForeignKey("businesses.id"),
        nullable=False,
        index=True,
    )

    store_id = Column(
        String(100),
        nullable=False,
        index=True,
    )

    transaction_id = Column(
        String(150),
        nullable=False,
        index=True,
    )

    date = Column(
        DateTime(timezone=True),
        nullable=False,
        index=True,
    )

    product_id = Column(
        String(100),
        nullable=False,
        index=True,
    )

    product_name = Column(
        String(250),
        nullable=False,
    )

    category = Column(
        String(150),
        nullable=False,
    )

    quantity = Column(
        Float,
        nullable=False,
    )

    unit_price = Column(
        Float,
        nullable=False,
    )

    discount = Column(
        Float,
        nullable=False,
        default=0,
    )

    revenue = Column(
        Float,
        nullable=False,
    )

    created_at = Column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    # Prevent duplicate product lines within the same business transaction.
    __table_args__ = (
        UniqueConstraint(
            "business_id",
            "store_id",
            "transaction_id",
            "product_id",
            name="uq_sale_business_transaction_product",
        ),
    )


class Inventory(Base):
    __tablename__ = "inventory"

    id = Column(Integer, primary_key=True, index=True)

    business_id = Column(
        Integer,
        ForeignKey("businesses.id"),
        nullable=False,
        index=True,
    )

    product_id = Column(
        String(100),
        nullable=False,
        index=True,
    )

    product_name = Column(
        String(250),
        nullable=True,
    )

    current_stock = Column(
        Float,
        nullable=False,
        default=0,
    )

    updated_at = Column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    __table_args__ = (
        UniqueConstraint(
            "business_id",
            "product_id",
            name="uq_inventory_business_product",
        ),
    )


class BusinessEvent(Base):
    __tablename__ = "business_events"

    id = Column(Integer, primary_key=True, index=True)
    business_id = Column(
        Integer,
        ForeignKey("businesses.id"),
        nullable=False,
        index=True,
    )
    title = Column(String(200), nullable=False)
    event_type = Column(String(50), nullable=False, default="General")
    start_date = Column(DateTime(timezone=True), nullable=False)
    end_date = Column(DateTime(timezone=True), nullable=False)
    expected_impact = Column(Float, nullable=False, default=0)
    description = Column(Text, nullable=True)
    created_at = Column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )


class SupplierOrder(Base):
    __tablename__ = "supplier_orders"

    id = Column(Integer, primary_key=True, index=True)
    business_id = Column(
        Integer,
        ForeignKey("businesses.id"),
        nullable=False,
        index=True,
    )
    product_id = Column(String(100), nullable=False, index=True)
    quantity = Column(Float, nullable=False)
    order_date = Column(DateTime(timezone=True), nullable=False)
    expected_arrival = Column(DateTime(timezone=True), nullable=False)
    status = Column(String(30), nullable=False, default="Ordered")
    created_at = Column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )


class NotificationSettings(Base):
    __tablename__ = "notification_settings"

    id = Column(Integer, primary_key=True, index=True)
    business_id = Column(
        Integer,
        ForeignKey("businesses.id"),
        nullable=False,
        unique=True,
        index=True,
    )
    email_enabled = Column(Boolean, nullable=False, default=True)
    notification_email = Column(String(255), nullable=True)
    sms_enabled = Column(Boolean, nullable=False, default=False)
    sms_recipient_phone = Column(String(50), nullable=True)
    whatsapp_enabled = Column(Boolean, nullable=False, default=False)
    whatsapp_recipient_phone = Column(String(50), nullable=True)
    low_stock_threshold = Column(Float, nullable=False, default=10)
    updated_at = Column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
        nullable=False,
    )
