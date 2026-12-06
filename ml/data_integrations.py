import json
import os
from urllib.request import Request, urlopen

import pandas as pd
from sqlalchemy import create_engine


def load_api_data(url=None, headers=None):
    url = url or os.getenv("EXTERNAL_API_URL")
    if not url:
        raise ValueError("EXTERNAL_API_URL is not configured.")

    request = Request(
        url,
        headers=headers or {"Accept": "application/json"},
        method="GET",
    )
    with urlopen(request, timeout=30) as response:
        payload = json.loads(response.read().decode("utf-8"))

    if isinstance(payload, dict):
        for key in ("data", "records", "results"):
            if key in payload:
                payload = payload[key]
                break
    if not isinstance(payload, list):
        raise ValueError("External API response must contain a record list.")
    return pd.DataFrame(payload)


def load_database_query(database_url=None, query=None):
    database_url = database_url or os.getenv("EXTERNAL_DATABASE_URL")
    query = query or os.getenv("EXTERNAL_DATABASE_QUERY")
    if not database_url:
        raise ValueError("EXTERNAL_DATABASE_URL is not configured.")
    if not query:
        raise ValueError("EXTERNAL_DATABASE_QUERY is not configured.")
    normalized = query.strip().lower()
    if not (
        normalized.startswith("select")
        or normalized.startswith("with")
    ):
        raise ValueError("Only read-only SELECT or WITH queries are allowed.")
    engine = create_engine(database_url)
    try:
        return pd.read_sql_query(query, engine)
    finally:
        engine.dispose()
