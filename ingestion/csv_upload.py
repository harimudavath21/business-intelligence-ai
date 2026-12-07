"""CSV ingestion utilities."""

from __future__ import annotations

import io

import pandas as pd


def load_csv_bytes(content: bytes) -> pd.DataFrame:
    """Load CSV bytes into a DataFrame with encoding fallback."""
    if not content or not content.strip():
        raise ValueError("Uploaded CSV file is empty.")

    last_error: Exception | None = None
    for encoding in ("utf-8", "utf-8-sig", "latin-1"):
        try:
            df = pd.read_csv(io.BytesIO(content), encoding=encoding)
            if df.empty and len(df.columns) == 0:
                raise ValueError("CSV file contains no columns or rows.")
            return df
        except UnicodeDecodeError as exc:
            last_error = exc
        except pd.errors.EmptyDataError as exc:
            raise ValueError("CSV file contains no parseable data.") from exc

    raise ValueError(f"Unable to decode CSV file: {last_error}")
