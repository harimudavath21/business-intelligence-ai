
import pandas as pd


def forecast_product_demand(df, days=7):

    required = [
        "date",
        "product_id",
        "product_name",
        "category",
        "quantity",
        "revenue"
    ]

    missing = set(required) - set(df.columns)

    if missing:
        raise ValueError(
            f"Missing required columns: {', '.join(sorted(missing))}"
        )

    if df.empty:
        raise ValueError("No sales data available.")

    data = df[required].copy()

    data["date"] = pd.to_datetime(data["date"], errors="coerce")
    data["quantity"] = pd.to_numeric(data["quantity"], errors="coerce")
    data["revenue"] = pd.to_numeric(data["revenue"], errors="coerce")

    data = data.dropna(subset=required)

    if data.empty:
        raise ValueError("No valid product sales records found.")

    if (data["quantity"] < 0).any() or (data["revenue"] < 0).any():
        raise ValueError("Quantity and revenue cannot be negative.")

    start_date = data["date"].min().normalize()
    end_date = data["date"].max().normalize()

    all_dates = pd.date_range(
        start=start_date,
        end=end_date,
        freq="D"
    )

    forecast_dates = pd.date_range(
        start=end_date + pd.Timedelta(days=1),
        periods=days,
        freq="D"
    )

    forecasts = []

    for product_id, product_data in data.groupby("product_id"):

        product_name = product_data["product_name"].iloc[-1]
        category = product_data["category"].iloc[-1]

        daily = (
            product_data.groupby(
                product_data["date"].dt.normalize()
            )
            .agg(
                quantity=("quantity", "sum"),
                revenue=("revenue", "sum")
            )
            .reindex(all_dates, fill_value=0)
        )

        recent = daily.tail(7)

        average_daily_quantity = recent["quantity"].mean()

        total_recent_quantity = recent["quantity"].sum()
        total_recent_revenue = recent["revenue"].sum()

        average_unit_revenue = (
            total_recent_revenue / total_recent_quantity
            if total_recent_quantity > 0
            else 0
        )

        predicted_quantity = max(0, average_daily_quantity)

        predicted_revenue = (
            predicted_quantity * average_unit_revenue
        )

        for forecast_date in forecast_dates:

            forecasts.append({
                "date": forecast_date,
                "product_id": product_id,
                "product_name": product_name,
                "category": category,
                "predicted_quantity": round(
                    predicted_quantity, 2
                ),
                "predicted_revenue": round(
                    predicted_revenue, 2
                )
            })

    return pd.DataFrame(forecasts)
