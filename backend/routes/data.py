"""Data management routes: CSV/Excel preview, upload, API ingestion, sample loading, history."""

from __future__ import annotations

import json
from typing import Any

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile
from pydantic import BaseModel
from sqlalchemy.orm import Session

from backend.dependencies import get_current_user, get_verified_business
from backend.services.ingestion_service import (
    ingest_dataframe_for_business,
    load_sample_dataset_for_business,
    parse_uploaded_file,
    preview_uploaded_file,
)
from config.settings import get_settings
from database.connection import get_db
from database.models import (
    Business,
    InventoryMovement,
    Product,
    Sale,
    UploadHistory,
    User,
)
from ingestion.api_ingestion import normalize_api_payload

router = APIRouter(prefix="/data", tags=["Data Management"])


class ApiIngestionPayload(BaseModel):
    dataset_type: str = "sales"
    source_name: str = "External API"
    column_mapping: dict[str, str] | None = None
    records: list[dict[str, Any]]


@router.post("/preview")
async def preview_data_file(
    file: UploadFile = File(...),
    dataset_type: str = Form(default="sales"),
    sheet_name: str | None = Form(default=None),
    _business: Business = Depends(get_verified_business),
):
    """Inspect uploaded CSV or Excel columns, suggest mappings, and preview sample rows."""
    content = await file.read()
    max_bytes = get_settings().MAX_UPLOAD_SIZE_MB * 1024 * 1024
    if len(content) > max_bytes:
        raise HTTPException(status_code=413, detail="Uploaded file exceeds maximum allowed size.")
    try:
        return preview_uploaded_file(
            file_name=file.filename or "upload.csv",
            content=content,
            dataset_type=dataset_type,
            sheet_name=sheet_name,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.post("/upload")
async def upload_data_file(
    file: UploadFile = File(...),
    dataset_type: str = Form(default="sales"),
    sheet_name: str | None = Form(default=None),
    column_mapping: str | None = Form(default=None),
    business: Business = Depends(get_verified_business),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Validate, map, deduplicate, and store uploaded CSV/Excel business data."""
    content = await file.read()
    max_bytes = get_settings().MAX_UPLOAD_SIZE_MB * 1024 * 1024
    if len(content) > max_bytes:
        raise HTTPException(status_code=413, detail="Uploaded file exceeds maximum allowed size.")

    parsed_mapping: dict[str, str] | None = None
    if column_mapping:
        try:
            parsed_mapping = json.loads(column_mapping)
        except json.JSONDecodeError:
            raise HTTPException(status_code=400, detail="Invalid JSON in column_mapping.")

    try:
        raw_df, file_type, _ = parse_uploaded_file(
            file_name=file.filename or "upload.csv",
            content=content,
            sheet_name=sheet_name,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    return ingest_dataframe_for_business(
        db=db,
        business=business,
        user_id=current_user.id,
        raw_df=raw_df,
        file_name=file.filename or "upload",
        file_type=file_type,
        dataset_type=dataset_type,
        column_mapping=parsed_mapping,
        is_sample=False,
    )


@router.post("/ingest-api")
def ingest_from_api(
    payload: ApiIngestionPayload,
    business: Business = Depends(get_verified_business),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Ingest structured JSON records from an external POS or e-commerce integration."""
    try:
        validation = normalize_api_payload(
            records=payload.records,
            dataset_type=payload.dataset_type,
            column_mapping=payload.column_mapping,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    if not validation.is_schema_valid:
        raise HTTPException(status_code=422, detail=validation.errors)

    return ingest_dataframe_for_business(
        db=db,
        business=business,
        user_id=current_user.id,
        raw_df=validation.valid_df,
        file_name=payload.source_name,
        file_type="api",
        dataset_type=payload.dataset_type,
        column_mapping=None,
        is_sample=False,
    )


@router.post("/load-sample")
def load_sample_data(
    business: Business = Depends(get_verified_business),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Load the 14-month retail demonstration dataset into the verified business."""
    return load_sample_dataset_for_business(db=db, business=business, user_id=current_user.id)


@router.delete("/clear-sample")
def clear_sample_data(
    business: Business = Depends(get_verified_business),
    db: Session = Depends(get_db),
):
    """Remove demonstration sample rows for the verified business while keeping real uploads."""
    del_sales = (
        db.query(Sale)
        .filter(Sale.business_id == business.id, Sale.is_sample.is_(True))
        .delete(synchronize_session=False)
    )
    del_inv = (
        db.query(InventoryMovement)
        .filter(
            InventoryMovement.business_id == business.id,
            InventoryMovement.is_sample.is_(True),
        )
        .delete(synchronize_session=False)
    )
    del_prod = (
        db.query(Product)
        .filter(Product.business_id == business.id, Product.is_sample.is_(True))
        .delete(synchronize_session=False)
    )
    db.commit()
    return {
        "cleared": True,
        "deleted_sales": del_sales,
        "deleted_inventory": del_inv,
        "deleted_products": del_prod,
    }


@router.get("/history")
def upload_history(
    limit: int = Query(default=50, ge=1, le=200),
    business: Business = Depends(get_verified_business),
    db: Session = Depends(get_db),
):
    """Return audit history of data uploads for the verified business."""
    rows = (
        db.query(UploadHistory)
        .filter(UploadHistory.business_id == business.id)
        .order_by(UploadHistory.created_at.desc())
        .limit(limit)
        .all()
    )
    return [
        {
            "id": r.id,
            "file_name": r.file_name,
            "file_type": r.file_type,
            "dataset_type": r.dataset_type,
            "status": r.status,
            "total_rows": r.total_rows,
            "inserted_rows": r.inserted_rows,
            "duplicate_rows": r.duplicate_rows,
            "error_rows": r.error_rows,
            "errors": json.loads(r.error_report) if r.error_report else [],
            "created_at": r.created_at.isoformat(),
        }
        for r in rows
    ]
