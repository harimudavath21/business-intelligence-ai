"""Tests for CSV/Excel ingestion, column mapping, validation, and duplicate detection."""

from __future__ import annotations

import io
import json

import pandas as pd

from tests.conftest import register_owner


def test_csv_upload_with_column_mapping_and_validation_errors(client):
    owner = register_owner(client, email="upload@store.com", business_name="UploadMart")
    token = owner["access_token"]
    biz_id = owner["user"]["businesses"][0]["id"]

    # Include 2 valid rows, 1 duplicate row, and 2 invalid rows (bad date & negative qty)
    csv_text = (
        "bill_no,sale_date,item,dept,qty,price\n"
        "ORD-1,2026-11-01,Whole Milk,Dairy,2,4.00\n"
        "ORD-1,2026-11-01,Whole Milk,Dairy,2,4.00\n"
        "ORD-2,not-a-date,Sourdough Bread,Bakery,1,5.00\n"
        "ORD-3,2026-11-02,Apple Juice,Beverages,-3,3.50\n"
        "ORD-4,2026-11-03,Coffee Beans,Beverages,4,12.50\n"
    )

    mapping = {
        "transaction_id": "bill_no",
        "order_date": "sale_date",
        "product_name": "item",
        "category": "dept",
        "quantity": "qty",
        "unit_price": "price",
    }

    resp = client.post(
        "/data/upload",
        params={"business_id": biz_id},
        headers={"Authorization": f"Bearer {token}"},
        data={"dataset_type": "sales", "column_mapping": json.dumps(mapping)},
        files={"file": ("custom_sales.csv", csv_text.encode("utf-8"), "text/csv")},
    )
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["total_rows"] == 5
    assert body["inserted_rows"] == 2
    assert body["duplicate_rows"] == 1
    assert body["error_rows"] == 2
    assert len(body["errors"]) == 2
    assert body["status"] == "partial"

    history = client.get(
        "/data/history",
        params={"business_id": biz_id},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert history.status_code == 200
    assert len(history.json()) == 1


def test_excel_preview_and_upload(client):
    owner = register_owner(client, email="excel@store.com", business_name="ExcelMart")
    token = owner["access_token"]
    biz_id = owner["user"]["businesses"][0]["id"]

    df = pd.DataFrame(
        [
            {
                "product_id": "EX-1",
                "product_name": "Green Tea",
                "category": "Beverages",
                "purchase_price": 2.0,
                "selling_price": 4.5,
                "current_stock": 80,
                "minimum_stock": 15,
            },
            {
                "product_id": "EX-2",
                "product_name": "Oat Milk",
                "category": "Dairy",
                "purchase_price": 1.8,
                "selling_price": 3.9,
                "current_stock": 5,
                "minimum_stock": 20,
            },
        ]
    )
    buf = io.BytesIO()
    with pd.ExcelWriter(buf, engine="openpyxl") as writer:
        df.to_excel(writer, index=False, sheet_name="Catalog")
    xlsx_bytes = buf.getvalue()

    prev = client.post(
        "/data/preview",
        params={"business_id": biz_id},
        headers={"Authorization": f"Bearer {token}"},
        data={"dataset_type": "products"},
        files={"file": ("catalog.xlsx", xlsx_bytes, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")},
    )
    assert prev.status_code == 200, prev.text
    assert prev.json()["sheets"] == ["Catalog"]
    assert prev.json()["total_rows"] == 2

    up = client.post(
        "/data/upload",
        params={"business_id": biz_id},
        headers={"Authorization": f"Bearer {token}"},
        data={"dataset_type": "products", "sheet_name": "Catalog"},
        files={"file": ("catalog.xlsx", xlsx_bytes, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")},
    )
    assert up.status_code == 200, up.text
    assert up.json()["inserted_rows"] == 2
    assert up.json()["status"] == "success"
