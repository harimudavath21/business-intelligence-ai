"""Data ingestion, validation, deduplication, and sample-loading service."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pandas as pd
from sqlalchemy.orm import Session

from config.settings import get_settings
from database.models import Business, InventoryMovement, Product, Sale, UploadHistory
from ingestion.column_mapper import (
    STANDARD_SCHEMAS,
    apply_column_mapping,
    suggest_column_mapping,
)
from ingestion.csv_upload import load_csv_bytes
from ingestion.excel_upload import get_excel_sheets, load_excel_bytes
from ingestion.validation import ValidationResult, validate_dataset


def parse_uploaded_file(
    file_name: str,
    content: bytes,
    sheet_name: str | None = None,
) -> tuple[pd.DataFrame, str, list[str]]:
    """Parse CSV or Excel bytes into a raw DataFrame plus metadata."""
    lower = file_name.lower()
    if lower.endswith(".csv"):
        df = load_csv_bytes(content)
        return df, "csv", []
    if lower.endswith(".xlsx"):
        sheets = get_excel_sheets(content)
        target_sheet: str | int = sheet_name if sheet_name and sheet_name in sheets else 0
        df = load_excel_bytes(content, sheet_name=target_sheet)
        return df, "xlsx", sheets
    raise ValueError("Unsupported file format. Only .csv and .xlsx files are supported.")


def preview_uploaded_file(
    file_name: str,
    content: bytes,
    dataset_type: str = "sales",
    sheet_name: str | None = None,
) -> dict[str, Any]:
    """Inspect uploaded file columns, suggest schema mapping, and return preview rows."""
    df, file_type, sheets = parse_uploaded_file(file_name, content, sheet_name=sheet_name)
    columns = [str(c).strip() for c in df.columns]
    suggested = suggest_column_mapping(columns, dataset_type=dataset_type)
    schema = STANDARD_SCHEMAS.get(dataset_type, STANDARD_SCHEMAS["sales"])
    preview_df = df.head(15).fillna("")
    return {
        "file_name": file_name,
        "file_type": file_type,
        "sheets": sheets,
        "total_rows": len(df),
        "columns": columns,
        "suggested_mapping": suggested,
        "required_fields": schema["required"],
        "optional_fields": schema["optional"],
        "preview_rows": preview_df.astype(str).to_dict(orient="records"),
    }


def ingest_dataframe_for_business(
    db: Session,
    business: Business,
    user_id: int | None,
    raw_df: pd.DataFrame,
    file_name: str,
    file_type: str,
    dataset_type: str = "sales",
    column_mapping: dict[str, str] | None = None,
    is_sample: bool = False,
) -> dict[str, Any]:
    """Validate, map, deduplicate against DB, persist records, and log UploadHistory."""
    mapped_df = apply_column_mapping(
        raw_df, mapping=column_mapping, dataset_type=dataset_type
    )
    validation: ValidationResult = validate_dataset(mapped_df, dataset_type=dataset_type)

    if not validation.is_schema_valid:
        history = UploadHistory(
            business_id=business.id,
            uploaded_by=user_id,
            file_name=file_name,
            file_type=file_type,
            dataset_type=dataset_type,
            status="failed",
            total_rows=validation.total_rows,
            inserted_rows=0,
            duplicate_rows=0,
            error_rows=len(validation.errors),
            error_report=json.dumps(validation.errors[:200]),
            column_mapping=json.dumps(column_mapping or {}),
        )
        db.add(history)
        db.commit()
        db.refresh(history)
        return {
            "upload_id": history.id,
            "status": "failed",
            "total_rows": validation.total_rows,
            "valid_rows": 0,
            "inserted_rows": 0,
            "duplicate_rows": 0,
            "error_rows": len(validation.errors),
            "missing_columns": validation.missing_columns,
            "errors": validation.errors[:100],
            "warnings": validation.warnings,
        }

    inserted_rows = 0
    db_duplicates = 0
    valid_df = validation.valid_df

    history = UploadHistory(
        business_id=business.id,
        uploaded_by=user_id,
        file_name=file_name,
        file_type=file_type,
        dataset_type=dataset_type,
        status="processing",
        total_rows=validation.total_rows,
        inserted_rows=0,
        duplicate_rows=validation.duplicate_rows,
        error_rows=validation.error_rows,
        error_report=json.dumps(validation.errors[:200]),
        column_mapping=json.dumps(column_mapping or {}),
    )
    db.add(history)
    db.flush()

    if not valid_df.empty:
        if dataset_type == "products":
            existing_pids = {
                r[0]
                for r in db.query(Product.product_id)
                .filter(Product.business_id == business.id)
                .all()
            }
            for rec in valid_df.to_dict(orient="records"):
                if rec["product_id"] in existing_pids:
                    # Update stock/pricing on existing SKU
                    prod = (
                        db.query(Product)
                        .filter(
                            Product.business_id == business.id,
                            Product.product_id == rec["product_id"],
                        )
                        .first()
                    )
                    if prod:
                        prod.product_name = rec["product_name"]
                        prod.category = rec["category"]
                        prod.purchase_price = rec["purchase_price"]
                        prod.selling_price = rec["selling_price"]
                        prod.current_stock = rec["current_stock"]
                        prod.minimum_stock = rec["minimum_stock"]
                        prod.maximum_stock = rec["maximum_stock"]
                        prod.supplier = rec["supplier"]
                        prod.lead_time = rec["lead_time"]
                        db_duplicates += 1
                    continue
                existing_pids.add(rec["product_id"])
                db.add(
                    Product(
                        business_id=business.id,
                        product_id=rec["product_id"],
                        product_name=rec["product_name"],
                        category=rec["category"],
                        purchase_price=rec["purchase_price"],
                        selling_price=rec["selling_price"],
                        current_stock=rec["current_stock"],
                        minimum_stock=rec["minimum_stock"],
                        maximum_stock=rec["maximum_stock"],
                        supplier=rec["supplier"],
                        lead_time=rec["lead_time"],
                        is_sample=is_sample,
                    )
                )
                inserted_rows += 1

        elif dataset_type == "sales":
            existing_keys = {
                (r[0], r[1])
                for r in db.query(Sale.transaction_id, Sale.product_id)
                .filter(Sale.business_id == business.id)
                .all()
            }
            product_map = {
                p.product_id: p
                for p in db.query(Product)
                .filter(Product.business_id == business.id)
                .all()
            }
            to_insert_mappings: list[dict[str, Any]] = []
            for rec in valid_df.to_dict(orient="records"):
                key = (rec["transaction_id"], rec["product_id"])
                if key in existing_keys:
                    db_duplicates += 1
                    continue
                existing_keys.add(key)

                prod_obj = product_map.get(rec["product_id"])
                if prod_obj is None:
                    # Auto-create catalog entry so product & inventory analytics stay consistent
                    prod_obj = Product(
                        business_id=business.id,
                        product_id=rec["product_id"],
                        product_name=rec["product_name"],
                        category=rec["category"],
                        purchase_price=rec["cost_price"],
                        selling_price=rec["unit_price"],
                        current_stock=25.0,
                        minimum_stock=10.0,
                        maximum_stock=300.0,
                        lead_time=business.default_lead_time_days,
                        is_sample=is_sample,
                    )
                    db.add(prod_obj)
                    db.flush()
                    product_map[rec["product_id"]] = prod_obj

                to_insert_mappings.append(
                    {
                        "business_id": business.id,
                        "transaction_id": rec["transaction_id"],
                        "order_date": rec["order_date"],
                        "product_id": rec["product_id"],
                        "product_ref_id": prod_obj.id,
                        "product_name": rec["product_name"],
                        "category": rec["category"],
                        "quantity": rec["quantity"],
                        "unit_price": rec["unit_price"],
                        "cost_price": rec["cost_price"],
                        "discount": rec["discount"],
                        "total_amount": rec["total_amount"],
                        "profit": rec["profit"],
                        "payment_method": rec["payment_method"],
                        "upload_id": history.id,
                        "is_sample": is_sample,
                    }
                )
                inserted_rows += 1
            if to_insert_mappings:
                db.bulk_insert_mappings(Sale, to_insert_mappings)

        elif dataset_type == "inventory":
            existing_inv = {
                r[0]
                for r in db.query(InventoryMovement.inventory_id)
                .filter(InventoryMovement.business_id == business.id)
                .all()
            }
            product_map = {
                p.product_id: p
                for p in db.query(Product)
                .filter(Product.business_id == business.id)
                .all()
            }
            for rec in valid_df.to_dict(orient="records"):
                if rec["inventory_id"] in existing_inv:
                    db_duplicates += 1
                    continue
                existing_inv.add(rec["inventory_id"])
                db.add(
                    InventoryMovement(
                        inventory_id=rec["inventory_id"],
                        business_id=business.id,
                        product_id=rec["product_id"],
                        product_name=rec["product_name"],
                        stock_in=rec["stock_in"],
                        stock_out=rec["stock_out"],
                        available_stock=rec["available_stock"],
                        transaction_date=rec["transaction_date"],
                        notes=rec["notes"],
                        upload_id=history.id,
                        is_sample=is_sample,
                    )
                )
                if rec["product_id"] in product_map:
                    product_map[rec["product_id"]].current_stock = rec["available_stock"]
                inserted_rows += 1

    total_dupes = validation.duplicate_rows + db_duplicates
    if inserted_rows == 0 and validation.error_rows > 0:
        status = "failed"
    elif validation.error_rows > 0 or total_dupes > 0:
        status = "partial" if inserted_rows > 0 else "duplicate_only"
    else:
        status = "success"

    history.status = status
    history.inserted_rows = inserted_rows
    history.duplicate_rows = total_dupes
    db.commit()
    db.refresh(history)

    return {
        "upload_id": history.id,
        "status": status,
        "total_rows": validation.total_rows,
        "valid_rows": validation.valid_rows,
        "inserted_rows": inserted_rows,
        "duplicate_rows": total_dupes,
        "error_rows": validation.error_rows,
        "missing_columns": [],
        "errors": validation.errors[:100],
        "warnings": validation.warnings,
    }


def load_sample_dataset_for_business(
    db: Session,
    business: Business,
    user_id: int,
) -> dict[str, Any]:
    """Load the clearly labeled 14-month retail demonstration dataset for a business."""
    sample_dir = Path(get_settings().SAMPLE_DATA_DIR)
    products_csv = sample_dir / "products_sample.csv"
    sales_csv = sample_dir / "retail_sales_sample.csv"
    inventory_csv = sample_dir / "inventory_sample.csv"

    if not (products_csv.exists() and sales_csv.exists()):
        from data.sample.generate_sample_data import generate_datasets

        generate_datasets(output_dir=sample_dir)

    prod_df = pd.read_csv(products_csv)
    sales_df = pd.read_csv(sales_csv)
    inv_df = pd.read_csv(inventory_csv)

    inv_res = ingest_dataframe_for_business(
        db=db,
        business=business,
        user_id=user_id,
        raw_df=inv_df,
        file_name="inventory_sample.csv (Demo)",
        file_type="sample",
        dataset_type="inventory",
        is_sample=True,
    )
    prod_res = ingest_dataframe_for_business(
        db=db,
        business=business,
        user_id=user_id,
        raw_df=prod_df,
        file_name="products_sample.csv (Demo)",
        file_type="sample",
        dataset_type="products",
        is_sample=True,
    )
    sales_res = ingest_dataframe_for_business(
        db=db,
        business=business,
        user_id=user_id,
        raw_df=sales_df,
        file_name="retail_sales_sample.csv (Demo)",
        file_type="sample",
        dataset_type="sales",
        is_sample=True,
    )

    return {
        "message": "Demonstration grocery/retail dataset loaded (14 months of historical records).",
        "products": prod_res,
        "sales": sales_res,
        "inventory": inv_res,
    }
