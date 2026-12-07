"""REST API and webhook payload ingestion adapter."""

from __future__ import annotations

from typing import Any

import pandas as pd

from ingestion.column_mapper import apply_column_mapping
from ingestion.validation import ValidationResult, validate_dataset


def normalize_api_payload(
    records: list[dict[str, Any]],
    dataset_type: str = "sales",
    column_mapping: dict[str, str] | None = None,
) -> ValidationResult:
    """Normalize and validate JSON records arriving from external POS/e-commerce APIs."""
    if not records:
        raise ValueError("Payload contains zero records.")

    df = pd.DataFrame(records)
    mapped = apply_column_mapping(df, mapping=column_mapping, dataset_type=dataset_type)
    return validate_dataset(mapped, dataset_type=dataset_type)
