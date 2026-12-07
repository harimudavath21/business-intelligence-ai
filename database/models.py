"""ORM models with strict business-level multi-tenant isolation."""

from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import (
    Boolean,
    Column,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import relationship

from database.connection import Base


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


class User(Base):
    """Registered business owner or authorized platform user."""

    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    full_name = Column(String(150), nullable=False)
    email = Column(String(255), unique=True, index=True, nullable=False)
    phone_number = Column(String(40), nullable=False)
    password_hash = Column(String(255), nullable=False)
    role = Column(String(30), nullable=False, default="owner")
    is_active = Column(Boolean, nullable=False, default=True)
    created_at = Column(DateTime(timezone=True), default=_utc_now, nullable=False)

    businesses = relationship(
        "Business",
        back_populates="owner",
        cascade="all, delete-orphan",
    )


class Business(Base):
    """Tenant business entity owned by a user."""

    __tablename__ = "businesses"

    id = Column(Integer, primary_key=True, index=True)
    owner_id = Column(
        Integer,
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    business_name = Column(String(200), nullable=False)
    category = Column(String(100), nullable=False, default="Retail")
    location = Column(String(200), nullable=False, default="Unknown")
    currency = Column(String(10), nullable=False, default="USD")
    default_lead_time_days = Column(Integer, nullable=False, default=7)
    created_at = Column(DateTime(timezone=True), default=_utc_now, nullable=False)

    owner = relationship("User", back_populates="businesses")
    products = relationship(
        "Product",
        back_populates="business",
        cascade="all, delete-orphan",
    )
    sales = relationship(
        "Sale",
        back_populates="business",
        cascade="all, delete-orphan",
    )
    inventory_movements = relationship(
        "InventoryMovement",
        back_populates="business",
        cascade="all, delete-orphan",
    )
    upload_histories = relationship(
        "UploadHistory",
        back_populates="business",
        cascade="all, delete-orphan",
    )
    model_runs = relationship(
        "ModelEvaluationRun",
        back_populates="business",
        cascade="all, delete-orphan",
    )


class Product(Base):
    """Product catalog and current inventory metadata scoped to a business."""

    __tablename__ = "products"
    __table_args__ = (
        UniqueConstraint("business_id", "product_id", name="uq_products_biz_pid"),
    )

    id = Column(Integer, primary_key=True, index=True)
    business_id = Column(
        Integer,
        ForeignKey("businesses.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    product_id = Column(String(64), nullable=False, index=True)
    product_name = Column(String(200), nullable=False, index=True)
    category = Column(String(100), nullable=False, index=True)
    purchase_price = Column(Float, nullable=False, default=0.0)
    selling_price = Column(Float, nullable=False, default=0.0)
    current_stock = Column(Float, nullable=False, default=0.0)
    minimum_stock = Column(Float, nullable=False, default=10.0)
    maximum_stock = Column(Float, nullable=False, default=500.0)
    supplier = Column(String(150), nullable=True)
    lead_time = Column(Integer, nullable=False, default=7)
    is_sample = Column(Boolean, nullable=False, default=False)
    created_at = Column(DateTime(timezone=True), default=_utc_now, nullable=False)
    updated_at = Column(
        DateTime(timezone=True), default=_utc_now, onupdate=_utc_now, nullable=False
    )

    business = relationship("Business", back_populates="products")
    sales = relationship("Sale", back_populates="product_ref")


class Sale(Base):
    """Order / sales transaction record scoped to a business."""

    __tablename__ = "sales"
    __table_args__ = (
        UniqueConstraint(
            "business_id",
            "transaction_id",
            "product_id",
            name="uq_sales_biz_tx_pid",
        ),
    )

    id = Column(Integer, primary_key=True, index=True)
    business_id = Column(
        Integer,
        ForeignKey("businesses.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    transaction_id = Column(String(100), nullable=False, index=True)
    order_date = Column(Date, nullable=False, index=True)
    product_id = Column(String(64), nullable=False, index=True)
    product_ref_id = Column(
        Integer,
        ForeignKey("products.id", ondelete="SET NULL"),
        nullable=True,
    )
    product_name = Column(String(200), nullable=False, index=True)
    category = Column(String(100), nullable=False, index=True)
    quantity = Column(Float, nullable=False)
    unit_price = Column(Float, nullable=False)
    cost_price = Column(Float, nullable=False, default=0.0)
    discount = Column(Float, nullable=False, default=0.0)
    total_amount = Column(Float, nullable=False)
    profit = Column(Float, nullable=False, default=0.0)
    payment_method = Column(String(60), nullable=False, default="Card")
    upload_id = Column(
        Integer,
        ForeignKey("upload_histories.id", ondelete="SET NULL"),
        nullable=True,
    )
    is_sample = Column(Boolean, nullable=False, default=False)
    created_at = Column(DateTime(timezone=True), default=_utc_now, nullable=False)

    business = relationship("Business", back_populates="sales")
    product_ref = relationship("Product", back_populates="sales")


class InventoryMovement(Base):
    """Stock movement ledger scoped to a business."""

    __tablename__ = "inventory_movements"
    __table_args__ = (
        UniqueConstraint(
            "business_id", "inventory_id", name="uq_inventory_biz_invid"
        ),
    )

    id = Column(Integer, primary_key=True, index=True)
    inventory_id = Column(String(64), nullable=False, index=True)
    business_id = Column(
        Integer,
        ForeignKey("businesses.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    product_id = Column(String(64), nullable=False, index=True)
    product_name = Column(String(200), nullable=False)
    stock_in = Column(Float, nullable=False, default=0.0)
    stock_out = Column(Float, nullable=False, default=0.0)
    available_stock = Column(Float, nullable=False, default=0.0)
    transaction_date = Column(Date, nullable=False, index=True)
    notes = Column(String(255), nullable=True)
    upload_id = Column(
        Integer,
        ForeignKey("upload_histories.id", ondelete="SET NULL"),
        nullable=True,
    )
    is_sample = Column(Boolean, nullable=False, default=False)
    created_at = Column(DateTime(timezone=True), default=_utc_now, nullable=False)

    business = relationship("Business", back_populates="inventory_movements")


class UploadHistory(Base):
    """Audit trail of CSV/Excel/API/DB data imports per business."""

    __tablename__ = "upload_histories"

    id = Column(Integer, primary_key=True, index=True)
    business_id = Column(
        Integer,
        ForeignKey("businesses.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    uploaded_by = Column(
        Integer,
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    file_name = Column(String(255), nullable=False)
    file_type = Column(String(30), nullable=False)
    dataset_type = Column(String(30), nullable=False, default="sales")
    status = Column(String(30), nullable=False)
    total_rows = Column(Integer, nullable=False, default=0)
    inserted_rows = Column(Integer, nullable=False, default=0)
    duplicate_rows = Column(Integer, nullable=False, default=0)
    error_rows = Column(Integer, nullable=False, default=0)
    error_report = Column(Text, nullable=True)
    column_mapping = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), default=_utc_now, nullable=False)

    business = relationship("Business", back_populates="upload_histories")


class ModelEvaluationRun(Base):
    """Persisted forecasting model training and evaluation summary per business."""

    __tablename__ = "model_evaluation_runs"

    id = Column(Integer, primary_key=True, index=True)
    business_id = Column(
        Integer,
        ForeignKey("businesses.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    model_name = Column(String(100), nullable=False)
    all_models_metrics = Column(Text, nullable=False)
    mae = Column(Float, nullable=False)
    rmse = Column(Float, nullable=False)
    wape = Column(Float, nullable=False)
    r2 = Column(Float, nullable=False)
    training_rows = Column(Integer, nullable=False, default=0)
    validation_rows = Column(Integer, nullable=False, default=0)
    test_rows = Column(Integer, nullable=False, default=0)
    artifact_path = Column(String(500), nullable=False)
    trained_at = Column(DateTime(timezone=True), default=_utc_now, nullable=False)

    business = relationship("Business", back_populates="model_runs")
