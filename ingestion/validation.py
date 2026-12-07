"""Row-level validation, type coercion, and duplicate detection for uploaded datasets."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

import pandas as pd

from ingestion.column_mapper import STANDARD_SCHEMAS


@dataclass
class ValidationResult:
    """Structured validation outcome preserving valid rows and explicit error diagnostics."""

    valid_df: pd.DataFrame
    errors: list[dict[str, Any]] = field(default_factory=list)
    duplicate_rows: int = 0
    total_rows: int = 0
    missing_columns: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)

    @property
    def is_schema_valid(self) -> bool:
        return len(self.missing_columns) == 0

    @property
    def valid_rows(self) -> int:
        return len(self.valid_df)

    @property
    def error_rows(self) -> int:
        return len(self.errors)


def _to_float(value: Any, default: float | None = None) -> float | None:
    if value is None:
        return default
    if isinstance(value, (int, float)):
        if pd.isna(value):
            return default
        return float(value)
    if isinstance(value, str):
        cleaned = value.strip().replace(",", "").replace("$", "").replace("₹", "")
        if not cleaned:
            return default
        value = cleaned
    try:
        num = float(value)
        return default if pd.isna(num) else num
    except (TypeError, ValueError):
        return None


def _to_str(value: Any, default: str = "") -> str:
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return default
    text = str(value).strip()
    return default if text.lower() in ("nan", "none", "<na>") else text


def validate_dataset(df: pd.DataFrame, dataset_type: str = "sales") -> ValidationResult:
    """Validate and normalize a mapped DataFrame for sales, products, or inventory."""
    dataset_type = dataset_type.lower().strip()
    if dataset_type not in STANDARD_SCHEMAS:
        raise ValueError(f"Unsupported dataset type: {dataset_type}")

    required_cols = STANDARD_SCHEMAS[dataset_type]["required"]
    missing = [col for col in required_cols if col not in df.columns]
    if missing:
        return ValidationResult(
            valid_df=pd.DataFrame(),
            errors=[
                {
                    "row": 0,
                    "field": ",".join(missing),
                    "message": f"Missing required columns: {', '.join(missing)}",
                }
            ],
            total_rows=len(df),
            missing_columns=missing,
        )

    if df.empty:
        return ValidationResult(
            valid_df=df.copy(),
            errors=[],
            total_rows=0,
            warnings=["Dataset contains headers but zero data rows."],
        )

    errors: list[dict[str, Any]] = []
    valid_records: list[dict[str, Any]] = []
    seen_keys: set[tuple[str, ...]] = set()
    duplicate_count = 0
    warnings: list[str] = []

    if dataset_type == "sales":
        parsed_dates = pd.to_datetime(df["order_date"], errors="coerce").dt.date.tolist()
        records = df.to_dict(orient="records")

        for idx, (row, parsed_date) in enumerate(zip(records, parsed_dates), start=1):
            if parsed_date is None or pd.isna(parsed_date):
                errors.append(
                    {
                        "row": idx,
                        "field": "order_date",
                        "value": str(row.get("order_date")),
                        "message": "Invalid or missing order_date.",
                    }
                )
                continue

            product_name = _to_str(row.get("product_name"))
            if not product_name:
                errors.append(
                    {
                        "row": idx,
                        "field": "product_name",
                        "value": "",
                        "message": "product_name cannot be empty.",
                    }
                )
                continue

            quantity = _to_float(row.get("quantity"))
            if quantity is None or quantity <= 0:
                errors.append(
                    {
                        "row": idx,
                        "field": "quantity",
                        "value": str(row.get("quantity")),
                        "message": "quantity must be a positive number.",
                    }
                )
                continue

            unit_price = _to_float(row.get("unit_price"))
            if unit_price is None or unit_price < 0:
                errors.append(
                    {
                        "row": idx,
                        "field": "unit_price",
                        "value": str(row.get("unit_price")),
                        "message": "unit_price must be a non-negative number.",
                    }
                )
                continue

            cost_price = _to_float(row.get("cost_price"), default=round(unit_price * 0.6, 2))
            if cost_price is None or cost_price < 0:
                errors.append(
                    {
                        "row": idx,
                        "field": "cost_price",
                        "value": str(row.get("cost_price")),
                        "message": "cost_price must be a valid non-negative number.",
                    }
                )
                continue

            discount = _to_float(row.get("discount"), default=0.0)
            if discount is None or discount < 0:
                errors.append(
                    {
                        "row": idx,
                        "field": "discount",
                        "value": str(row.get("discount")),
                        "message": "discount cannot be negative.",
                    }
                )
                continue

            computed_total = round(max(0.0, quantity * unit_price - discount), 2)
            total_amount = _to_float(row.get("total_amount"), default=computed_total)
            if total_amount is None or total_amount < 0:
                errors.append(
                    {
                        "row": idx,
                        "field": "total_amount",
                        "value": str(row.get("total_amount")),
                        "message": "total_amount must be non-negative.",
                    }
                )
                continue

            product_id = _to_str(row.get("product_id")) or (
                "SKU-" + "".join(ch for ch in product_name.upper() if ch.isalnum())[:10]
            )
            transaction_id = _to_str(row.get("transaction_id")) or (
                f"TXN-{parsed_date.strftime('%Y%m%d')}-{idx}"
            )
            category = _to_str(row.get("category"), default="Uncategorized") or "Uncategorized"
            payment_method = _to_str(row.get("payment_method"), default="Card") or "Card"

            dedup_key = (transaction_id, product_id)
            if dedup_key in seen_keys:
                duplicate_count += 1
                continue
            seen_keys.add(dedup_key)

            profit = round(total_amount - (cost_price * quantity), 2)
            valid_records.append(
                {
                    "transaction_id": transaction_id,
                    "order_date": parsed_date,
                    "product_id": product_id,
                    "product_name": product_name,
                    "category": category,
                    "quantity": round(quantity, 4),
                    "unit_price": round(unit_price, 4),
                    "cost_price": round(cost_price, 4),
                    "discount": round(discount, 4),
                    "total_amount": round(total_amount, 2),
                    "profit": profit,
                    "payment_method": payment_method,
                }
            )

    elif dataset_type == "products":
        records = df.to_dict(orient="records")
        for idx, row in enumerate(records, start=1):
            product_id = _to_str(row.get("product_id"))
            product_name = _to_str(row.get("product_name"))
            if not product_id or not product_name:
                errors.append(
                    {
                        "row": idx,
                        "field": "product_id/product_name",
                        "message": "Both product_id and product_name are required.",
                    }
                )
                continue

            selling_price = _to_float(row.get("selling_price"))
            if selling_price is None or selling_price < 0:
                errors.append(
                    {
                        "row": idx,
                        "field": "selling_price",
                        "value": str(row.get("selling_price")),
                        "message": "selling_price must be a non-negative number.",
                    }
                )
                continue

            purchase_price = _to_float(
                row.get("purchase_price"), default=round(selling_price * 0.6, 2)
            )
            current_stock = _to_float(row.get("current_stock"), default=0.0)
            minimum_stock = _to_float(row.get("minimum_stock"), default=10.0)
            maximum_stock = _to_float(row.get("maximum_stock"), default=500.0)
            lead_time_val = _to_float(row.get("lead_time"), default=7.0)

            if (
                purchase_price is None
                or purchase_price < 0
                or current_stock is None
                or current_stock < 0
                or minimum_stock is None
                or minimum_stock < 0
                or maximum_stock is None
                or maximum_stock < 0
                or lead_time_val is None
                or lead_time_val < 0
            ):
                errors.append(
                    {
                        "row": idx,
                        "field": "numeric_fields",
                        "message": "Stock, purchase_price, and lead_time fields must be non-negative.",
                    }
                )
                continue

            dedup_key = (product_id,)
            if dedup_key in seen_keys:
                duplicate_count += 1
                continue
            seen_keys.add(dedup_key)

            valid_records.append(
                {
                    "product_id": product_id,
                    "product_name": product_name,
                    "category": _to_str(row.get("category"), default="Uncategorized") or "Uncategorized",
                    "purchase_price": round(purchase_price, 2),
                    "selling_price": round(selling_price, 2),
                    "current_stock": round(current_stock, 2),
                    "minimum_stock": round(minimum_stock, 2),
                    "maximum_stock": round(max(maximum_stock, minimum_stock), 2),
                    "supplier": _to_str(row.get("supplier")) or None,
                    "lead_time": max(1, int(round(lead_time_val))),
                }
            )

    elif dataset_type == "inventory":
        parsed_dates = pd.to_datetime(df["transaction_date"], errors="coerce").dt.date.tolist()
        records = df.to_dict(orient="records")
        for idx, (row, parsed_date) in enumerate(zip(records, parsed_dates), start=1):
            product_id = _to_str(row.get("product_id"))
            if not product_id:
                errors.append(
                    {
                        "row": idx,
                        "field": "product_id",
                        "message": "product_id is required.",
                    }
                )
                continue

            if parsed_date is None or pd.isna(parsed_date):
                errors.append(
                    {
                        "row": idx,
                        "field": "transaction_date",
                        "value": str(row.get("transaction_date")),
                        "message": "Invalid or missing transaction_date.",
                    }
                )
                continue

            available_stock = _to_float(row.get("available_stock"))
            stock_in = _to_float(row.get("stock_in"), default=0.0)
            stock_out = _to_float(row.get("stock_out"), default=0.0)
            if (
                available_stock is None
                or available_stock < 0
                or stock_in is None
                or stock_in < 0
                or stock_out is None
                or stock_out < 0
            ):
                errors.append(
                    {
                        "row": idx,
                        "field": "stock",
                        "message": "Stock values must be non-negative numbers.",
                    }
                )
                continue

            inventory_id = _to_str(row.get("inventory_id")) or (
                f"INV-{parsed_date.strftime('%Y%m%d')}-{product_id}-{idx}"
            )
            dedup_key = (inventory_id,)
            if dedup_key in seen_keys:
                duplicate_count += 1
                continue
            seen_keys.add(dedup_key)

            valid_records.append(
                {
                    "inventory_id": inventory_id,
                    "product_id": product_id,
                    "product_name": _to_str(row.get("product_name"), default=product_id) or product_id,
                    "stock_in": round(stock_in, 2),
                    "stock_out": round(stock_out, 2),
                    "available_stock": round(available_stock, 2),
                    "transaction_date": parsed_date,
                    "notes": _to_str(row.get("notes")) or None,
                }
            )

    if duplicate_count > 0:
        warnings.append(f"Skipped {duplicate_count} duplicate record(s) found inside file.")

    return ValidationResult(
        valid_df=pd.DataFrame(valid_records),
        errors=errors,
        duplicate_rows=duplicate_count,
        total_rows=len(df),
        missing_columns=[],
        warnings=warnings,
    )
