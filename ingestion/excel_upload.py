"""Excel (.xlsx) ingestion utilities."""

from __future__ import annotations

import io

import openpyxl
import pandas as pd


def get_excel_sheets(content: bytes) -> list[str]:
    """Return worksheet names from an Excel workbook."""
    if not content:
        raise ValueError("Uploaded Excel file is empty.")
    wb = openpyxl.load_workbook(io.BytesIO(content), read_only=True, data_only=True)
    try:
        return list(wb.sheetnames)
    finally:
        wb.close()


def load_excel_bytes(content: bytes, sheet_name: str | int = 0) -> pd.DataFrame:
    """Load an Excel sheet into a pandas DataFrame."""
    if not content:
        raise ValueError("Uploaded Excel file is empty.")
    try:
        df = pd.read_excel(io.BytesIO(content), sheet_name=sheet_name, engine="openpyxl")
    except Exception as exc:
        raise ValueError(f"Failed to read Excel workbook: {exc}") from exc

    if df.empty and len(df.columns) == 0:
        raise ValueError("Excel worksheet contains no columns or rows.")
    return df
