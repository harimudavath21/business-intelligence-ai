"""External relational database ingestion adapter (PostgreSQL/MySQL/SQLite)."""

from __future__ import annotations

import re

import pandas as pd
from sqlalchemy import create_engine, text

from ingestion.column_mapper import apply_column_mapping
from ingestion.validation import ValidationResult, validate_dataset

_VALID_IDENTIFIER = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*(\.[A-Za-z_][A-Za-z0-9_]*)?$")


def fetch_external_table(
    connection_url: str,
    table_name: str,
    dataset_type: str = "sales",
    limit: int = 5000,
    column_mapping: dict[str, str] | None = None,
) -> ValidationResult:
    """Safely inspect an external SQL table and validate records into the standard schema."""
    if not _VALID_IDENTIFIER.fullmatch(table_name.strip()):
        raise ValueError("Invalid table identifier.")
    if limit <= 0 or limit > 100000:
        raise ValueError("Limit must be between 1 and 100,000 rows.")

    engine = create_engine(connection_url, pool_pre_ping=True)
    try:
        query = text(f"SELECT * FROM {table_name.strip()} LIMIT :row_limit")
        with engine.connect() as conn:
            df = pd.read_sql_query(query, conn, params={"row_limit": limit})
    finally:
        engine.dispose()

    mapped = apply_column_mapping(df, mapping=column_mapping, dataset_type=dataset_type)
    return validate_dataset(mapped, dataset_type=dataset_type)
