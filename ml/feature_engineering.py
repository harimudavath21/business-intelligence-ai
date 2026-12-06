
import pandas as pd


def prepare_daily_sales(df):
    """Aggregate transaction records into daily business revenue."""

    data = df.copy()
    data["date"] = pd.to_datetime(data["date"])

    daily = (
        data.groupby("date", as_index=False)
        .agg(
            revenue=("revenue", "sum"),
            orders=("transaction_id", "nunique"),
            units_sold=("quantity", "sum")
        )
        .sort_values("date")
    )

    # Assumes the uploaded transaction data is complete.
    # Missing calendar dates are treated as zero-sales days.
    daily = daily.set_index("date")

    full_dates = pd.date_range(
        start=daily.index.min(),
        end=daily.index.max(),
        freq="D"
    )

    daily = daily.reindex(full_dates, fill_value=0)
    daily.index.name = "date"

    return daily.reset_index()


def create_features(data):
    """Create calendar, lag and rolling-average features."""

    df = data.copy()

    df["day_of_week"] = df["date"].dt.dayofweek
    df["day_of_month"] = df["date"].dt.day
    df["month"] = df["date"].dt.month
    df["is_weekend"] = (df["day_of_week"] >= 5).astype(int)

    for lag in [1, 7, 14, 28]:
        df[f"lag_{lag}"] = df["revenue"].shift(lag)

    df["rolling_mean_7"] = (
        df["revenue"].shift(1).rolling(7).mean()
    )

    df["rolling_mean_28"] = (
        df["revenue"].shift(1).rolling(28).mean()
    )

    return df


FEATURE_COLUMNS = [
    "day_of_week",
    "day_of_month",
    "month",
    "is_weekend",
    "lag_1",
    "lag_7",
    "lag_14",
    "lag_28",
    "rolling_mean_7",
    "rolling_mean_28"
]
