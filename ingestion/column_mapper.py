"""Standard schemas and intelligent column mapping utilities."""

from __future__ import annotations

import pandas as pd

STANDARD_SCHEMAS: dict[str, dict[str, list[str]]] = {
    "sales": {
        "required": ["order_date", "product_name", "quantity", "unit_price"],
        "optional": [
            "transaction_id",
            "product_id",
            "category",
            "cost_price",
            "discount",
            "total_amount",
            "payment_method",
        ],
    },
    "products": {
        "required": ["product_id", "product_name", "category", "selling_price"],
        "optional": [
            "purchase_price",
            "current_stock",
            "minimum_stock",
            "maximum_stock",
            "supplier",
            "lead_time",
        ],
    },
    "inventory": {
        "required": ["product_id", "available_stock", "transaction_date"],
        "optional": [
            "inventory_id",
            "product_name",
            "stock_in",
            "stock_out",
            "notes",
        ],
    },
}

_SYNONYMS: dict[str, list[str]] = {
    "transaction_id": [
        "transaction_id",
        "order_id",
        "invoice_id",
        "bill_no",
        "receipt_id",
        "txn_id",
    ],
    "order_date": [
        "order_date",
        "date",
        "sale_date",
        "transaction_date",
        "created_at",
        "invoice_date",
    ],
    "product_id": ["product_id", "sku", "item_code", "item_id", "prod_id", "code"],
    "product_name": ["product_name", "product", "item_name", "item", "title", "name"],
    "category": ["category", "product_category", "department", "group", "type"],
    "quantity": ["quantity", "qty", "units", "units_sold", "count", "sold_qty"],
    "unit_price": [
        "unit_price",
        "price",
        "selling_price",
        "rate",
        "mrp",
        "sale_price",
    ],
    "cost_price": [
        "cost_price",
        "purchase_price",
        "cost",
        "unit_cost",
        "buying_price",
    ],
    "discount": ["discount", "discount_amount", "promo_discount"],
    "total_amount": [
        "total_amount",
        "total",
        "revenue",
        "amount",
        "net_amount",
        "line_total",
    ],
    "payment_method": ["payment_method", "payment", "payment_mode", "pay_type"],
    "purchase_price": ["purchase_price", "cost_price", "cost", "unit_cost"],
    "selling_price": ["selling_price", "unit_price", "price", "mrp"],
    "current_stock": [
        "current_stock",
        "stock",
        "stock_on_hand",
        "on_hand",
        "available_stock",
        "qty_in_stock",
    ],
    "minimum_stock": [
        "minimum_stock",
        "min_stock",
        "reorder_level",
        "safety_stock",
        "threshold",
    ],
    "maximum_stock": ["maximum_stock", "max_stock", "capacity"],
    "supplier": ["supplier", "vendor", "supplier_name", "vendor_name"],
    "lead_time": ["lead_time", "lead_time_days", "restock_days"],
    "inventory_id": ["inventory_id", "movement_id", "ledger_id", "ref_id"],
    "stock_in": ["stock_in", "restocked", "received_qty", "inbound"],
    "stock_out": ["stock_out", "issued", "sold_qty", "outbound"],
    "available_stock": ["available_stock", "current_stock", "closing_stock", "stock"],
    "transaction_date": ["transaction_date", "date", "movement_date", "updated_at"],
    "notes": ["notes", "reason", "remarks", "comment"],
}


def _normalize_col(name: str) -> str:
    return str(name).strip().lower().replace(" ", "_").replace("-", "_")


def suggest_column_mapping(
    columns: list[str], dataset_type: str = "sales"
) -> dict[str, str]:
    """Suggest mapping from uploaded source column names to standard schema fields."""
    schema = STANDARD_SCHEMAS.get(dataset_type, STANDARD_SCHEMAS["sales"])
    target_fields = schema["required"] + schema["optional"]
    normalized_source = {_normalize_col(c): c for c in columns}

    mapping: dict[str, str] = {}
    used_sources: set[str] = set()

    for target in target_fields:
        candidates = _SYNONYMS.get(target, [target])
        for candidate in candidates:
            if candidate in normalized_source:
                src_col = normalized_source[candidate]
                if src_col not in used_sources:
                    mapping[target] = src_col
                    used_sources.add(src_col)
                    break
    return mapping


def apply_column_mapping(
    df: pd.DataFrame,
    mapping: dict[str, str] | None = None,
    dataset_type: str = "sales",
) -> pd.DataFrame:
    """Rename uploaded columns to standard schema names without dropping unmapped extras."""
    cleaned = df.copy()
    cleaned.columns = [str(c).strip() for c in cleaned.columns]

    auto_map = suggest_column_mapping(list(cleaned.columns), dataset_type=dataset_type)
    effective_map = {**auto_map, **(mapping or {})}

    # Build source -> target rename dictionary (skip blanks or missing columns)
    rename_dict: dict[str, str] = {}
    for target_col, source_col in effective_map.items():
        if source_col and source_col in cleaned.columns and target_col:
            rename_dict[source_col] = target_col

    if rename_dict:
        cleaned = cleaned.rename(columns=rename_dict)
    return cleaned
