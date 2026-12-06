
import pandas as pd

REQUIRED_COLUMNS = [
    "business_id",
    "store_id",
    "transaction_id",
    "date",
    "product_id",
    "product_name",
    "category",
    "quantity",
    "unit_price",
    "discount",
    "revenue"
]


def validate_sales_data(df):

    df = df.copy()

    # Check required columns
    missing = set(REQUIRED_COLUMNS) - set(df.columns)

    if missing:
        raise ValueError(f"Missing columns: {missing}")

    # Convert data types
    df["date"] = pd.to_datetime(df["date"], errors="coerce")

    numeric_columns = [
        "quantity", "unit_price", "discount", "revenue"
    ]

    for col in numeric_columns:
        df[col] = pd.to_numeric(df[col], errors="coerce")

    # Check missing or invalid values
    if df[REQUIRED_COLUMNS].isnull().any().any():
        raise ValueError("Missing or invalid values found")

    # Validate numeric values
    if (df["quantity"] <= 0).any():
        raise ValueError("Quantity must be greater than zero")

    if (
        (df["unit_price"] < 0).any()
        or (df["discount"] < 0).any()
        or (df["revenue"] < 0).any()
    ):
        raise ValueError("Invalid price or revenue")

    # Remove duplicate product lines
    df = df.drop_duplicates(
        subset=["business_id", "store_id", "transaction_id", "product_id"]
    )

    return df
