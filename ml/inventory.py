
import math
import pandas as pd


def build_inventory_report(
    sales_df,
    inventory_df,
    forecast_days=7,
    lead_time_days=3,
    safety_stock_days=2,
    incoming_orders=None,
):
    """
    Build an inventory report using recent product demand.

    All inventory products are retained, including products
    without matching sales records.
    """

    sales_required = {
        "date",
        "product_id",
        "product_name",
        "category",
        "quantity",
    }
    inventory_required = {"product_id", "current_stock"}

    missing_sales = sales_required - set(sales_df.columns)
    missing_inventory = inventory_required - set(inventory_df.columns)

    if missing_sales:
        raise ValueError(
            "Sales data is missing columns: "
            + ", ".join(sorted(missing_sales))
        )

    if missing_inventory:
        raise ValueError(
            "Inventory data is missing columns: "
            + ", ".join(sorted(missing_inventory))
        )

    if not isinstance(forecast_days, int) or forecast_days < 1:
        raise ValueError("Forecast days must be a positive whole number.")

    if lead_time_days < 0 or safety_stock_days < 0:
        raise ValueError(
            "Lead time and safety stock days cannot be negative."
        )

    # Prepare inventory first. Inventory is the main product catalog.
    stock = inventory_df.copy()

    stock["product_id"] = stock["product_id"].astype(str).str.strip()
    stock["current_stock"] = pd.to_numeric(
        stock["current_stock"], errors="coerce"
    )

    if "product_name" not in stock.columns:
        stock["product_name"] = ""

    stock["product_name"] = (
        stock["product_name"].fillna("").astype(str).str.strip()
    )

    stock = stock.dropna(
        subset=["product_id", "current_stock"]
    )

    if stock.empty:
        raise ValueError("There are no valid inventory quantities.")

    if (stock["current_stock"] < 0).any():
        raise ValueError("Current stock cannot be negative.")

    if stock["product_id"].duplicated().any():
        raise ValueError(
            "Inventory contains duplicate product IDs. "
            "Keep one row per product."
        )

    # Prepare sales data.
    sales = sales_df.copy()

    sales["product_id"] = sales["product_id"].astype(str).str.strip()
    sales["date"] = pd.to_datetime(
        sales["date"], errors="coerce"
    )
    sales["quantity"] = pd.to_numeric(
        sales["quantity"], errors="coerce"
    )

    sales = sales.dropna(
        subset=["date", "product_id", "quantity"]
    )

    if (sales["quantity"] < 0).any():
        raise ValueError("Sales quantity cannot be negative.")

    sales["date"] = sales["date"].dt.normalize()

    # Use the latest available sales date as the end of the
    # demand-analysis window.
    if not sales.empty:
        last_date = sales["date"].max()
        recent_start = last_date - pd.Timedelta(
            days=forecast_days - 1
        )

        recent_sales = sales[
            sales["date"].between(recent_start, last_date)
        ]

        demand_summary = (
            recent_sales.groupby("product_id")
            .agg(
                units_sold_in_period=("quantity", "sum")
            )
            .reset_index()
        )

        # Get the latest known product names and categories.
        product_details = (
            sales.sort_values("date")
            .groupby("product_id")
            .agg(
                sales_product_name=("product_name", "last"),
                category=("category", "last"),
            )
            .reset_index()
        )

        demand_summary = demand_summary.merge(
            product_details,
            on="product_id",
            how="left",
        )

    else:
        demand_summary = pd.DataFrame(
            columns=[
                "product_id",
                "units_sold_in_period",
                "sales_product_name",
                "category",
            ]
        )

    # IMPORTANT:
    # Start with inventory and LEFT JOIN sales demand.
    # This preserves every inventory product.
    report = stock.merge(
        demand_summary,
        on="product_id",
        how="left",
    )

    report["units_sold_in_period"] = (
        report["units_sold_in_period"].fillna(0)
    )

    report["average_daily_demand"] = (
        report["units_sold_in_period"] / forecast_days
    )

    # Prefer the inventory product name, falling back to sales.
    report["product_name"] = report["product_name"].where(
        report["product_name"].str.strip() != "",
        report["sales_product_name"].fillna("Unknown Product"),
    )

    report["category"] = report["category"].fillna("Uncategorized")

    report["incoming_units"] = 0.0
    if incoming_orders is not None and not incoming_orders.empty:
        incoming = incoming_orders.copy()
        if "product_id" in incoming and "quantity" in incoming:
            incoming["product_id"] = incoming["product_id"].astype(str).str.strip()
            incoming["quantity"] = pd.to_numeric(
                incoming["quantity"], errors="coerce"
            ).fillna(0)
            incoming_summary = (
                incoming.groupby("product_id", as_index=False)["quantity"]
                .sum()
                .rename(columns={"quantity": "incoming_units"})
            )
            report = report.drop(columns=["incoming_units"], errors="ignore")
            report = report.merge(
                incoming_summary,
                on="product_id",
                how="left",
            )
            report["incoming_units"] = report["incoming_units"].fillna(0)
    else:
        report["incoming_units"] = 0.0

    effective_stock = report["current_stock"] + report["incoming_units"]
    report["effective_stock"] = effective_stock

    demand = report["average_daily_demand"]
    stock_quantity = report["effective_stock"]

    # Stock coverage.
    report["days_of_stock_remaining"] = (
        stock_quantity / demand.where(demand > 0)
    )

    # Demand expected during supplier lead time.
    report["expected_demand_during_lead_time"] = (
        demand * lead_time_days
    )

    # Additional safety stock.
    report["safety_stock_units"] = (
        demand * safety_stock_days
    )

    # Replenishment quantity.
    target_stock = demand * (
        lead_time_days + safety_stock_days
    )

    report["recommended_reorder_quantity"] = (
        (target_stock - stock_quantity)
        .clip(lower=0)
        .apply(math.ceil)
    )

    # Estimated demand over the selected forecast period.
    report["estimated_demand_next_period"] = (
        demand * forecast_days
    ).round(2)

    def classify(row):
        if row["average_daily_demand"] <= 0:
            return "No recent sales"

        if row["effective_stock"] <= 0:
            return "Out of stock"

        if row["days_of_stock_remaining"] <= lead_time_days:
            return "Reorder urgently"

        if row["days_of_stock_remaining"] <= (
            lead_time_days + safety_stock_days
        ):
            return "Low stock"

        return "Stock sufficient"

    report["stock_status"] = report.apply(
        classify,
        axis=1,
    )

    report["days_of_stock_remaining"] = (
        report["days_of_stock_remaining"].round(1)
    )

    report = report.sort_values(
        ["recommended_reorder_quantity", "average_daily_demand"],
        ascending=[False, False],
    ).reset_index(drop=True)

    return report
