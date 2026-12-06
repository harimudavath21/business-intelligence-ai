
import pandas as pd


ALERT_COLUMNS = [
    "category",
    "severity",
    "title",
    "message",
    "date",
]


def build_business_alerts(sales_df, inventory_report=None):
    """
    Generate rule-based business alerts using sales history.

    Inventory alerts are generated only when a valid inventory
    report is explicitly supplied.
    """

    alerts = []

    def add_alert(category, severity, title, message, alert_date=""):
        alerts.append({
            "category": category,
            "severity": severity,
            "title": title,
            "message": message,
            "date": alert_date,
        })

    # 1. Validate sales data
    required = {"date", "revenue"}

    if sales_df is None or sales_df.empty:
        raise ValueError("No sales records available.")

    if not required.issubset(sales_df.columns):
        raise ValueError(
            "Sales data must contain date and revenue columns."
        )

    data = sales_df.copy()

    data["date"] = pd.to_datetime(
        data["date"], errors="coerce"
    )

    data["revenue"] = pd.to_numeric(
        data["revenue"], errors="coerce"
    )

    data = data.dropna(subset=["date", "revenue"])

    if data.empty:
        raise ValueError("No valid sales records found.")

    if (data["revenue"] < 0).any():
        raise ValueError("Revenue cannot contain negative values.")

    # 2. Aggregate daily revenue
    daily = (
        data.groupby(data["date"].dt.normalize())["revenue"]
        .sum()
        .sort_index()
    )

    average_revenue = daily.mean()
    std_revenue = daily.std()

    # 3. Historical high-sales alerts
    if len(daily) >= 3 and pd.notna(std_revenue) and std_revenue > 0:
        high_threshold = average_revenue + std_revenue

        for date, revenue in daily[daily >= high_threshold].items():
            add_alert(
                "High Sales",
                "Medium",
                "High revenue recorded",
                (
                    f"Revenue was ₹{revenue:,.2f}, "
                    f"above the historical average of "
                    f"₹{average_revenue:,.2f}."
                ),
                date.strftime("%Y-%m-%d"),
            )

    # 4. Historical low-sales alerts
    if len(daily) >= 3 and pd.notna(std_revenue) and std_revenue > 0:
        low_threshold = max(0, average_revenue - std_revenue)

        for date, revenue in daily[daily < low_threshold].items():
            add_alert(
                "Low Sales",
                "Medium",
                "Revenue below historical range",
                (
                    f"Revenue was ₹{revenue:,.2f}, "
                    f"below the historical lower threshold of "
                    f"₹{low_threshold:,.2f}. "
                    "Review demand, pricing, promotions and operations."
                ),
                date.strftime("%Y-%m-%d"),
            )

    # 5. Weekday sales opportunities
    if len(daily) >= 14:
        weekday_data = daily.to_frame(name="revenue")
        weekday_data["weekday"] = weekday_data.index.dayofweek

        weekday_average = weekday_data.groupby(
            "weekday"
        )["revenue"].mean()

        strong_weekdays = weekday_average[
            weekday_average >= average_revenue * 1.20
        ]

        last_date = daily.index.max()

        next_dates = pd.date_range(
            start=last_date + pd.Timedelta(days=1),
            periods=7,
            freq="D",
        )

        for future_date in next_dates:
            weekday = future_date.dayofweek

            if weekday in strong_weekdays.index:
                expected = weekday_average.loc[weekday]

                add_alert(
                    "Sales Opportunity",
                    "Medium",
                    "Potential high-sales day",
                    (
                        f"Historical sales for this weekday average "
                        f"₹{expected:,.2f}. "
                        "Consider preparing stock and staff."
                    ),
                    future_date.strftime("%Y-%m-%d"),
                )
    else:
        add_alert(
            "Sales Opportunity",
            "Info",
            "More sales history needed",
            (
                "At least 14 days of sales history are needed "
                "to identify reliable weekday sales opportunities."
            ),
        )

    # 6. Sales anomaly detection
    if len(daily) >= 8:
        latest_revenue = daily.iloc[-1]
        previous_average = daily.iloc[-8:-1].mean()

        if previous_average > 0:
            change = (
                (latest_revenue - previous_average)
                / previous_average
            ) * 100

            if change >= 30:
                add_alert(
                    "Sales Anomaly",
                    "Medium",
                    "Unusual increase in sales",
                    (
                        f"Latest daily revenue increased by "
                        f"{change:.1f}% compared with the "
                        "previous 7-day average."
                    ),
                    daily.index[-1].strftime("%Y-%m-%d"),
                )

            elif change <= -30:
                add_alert(
                    "Sales Anomaly",
                    "High",
                    "Significant sales drop",
                    (
                        f"Latest daily revenue decreased by "
                        f"{abs(change):.1f}% compared with the "
                        "previous 7-day average. Investigate "
                        "possible causes."
                    ),
                    daily.index[-1].strftime("%Y-%m-%d"),
                )
    else:
        add_alert(
            "Sales Anomaly",
            "Info",
            "More data needed for anomaly detection",
            "At least 8 days of sales history are needed.",
        )

    # 7. Optional inventory alerts
    # Do not generate inventory alerts when no inventory
    # dataset/report has been supplied.
    if inventory_report is not None and not inventory_report.empty:

        for _, product in inventory_report.iterrows():

            status = str(product.get("stock_status", ""))

            product_name = str(
                product.get("product_name", "Unknown product")
            )

            current_stock = product.get("current_stock", 0)

            reorder_qty = product.get(
                "recommended_reorder_quantity", 0
            )

            if status == "Out of stock":
                severity = "Critical"
            elif status == "Reorder urgently":
                severity = "High"
            elif status == "Low stock":
                severity = "Medium"
            else:
                continue

            add_alert(
                "Inventory",
                severity,
                f"Stock alert: {product_name}",
                (
                    f"Current stock: {current_stock}. "
                    f"Suggested reorder: {reorder_qty} units. "
                    f"Status: {status}."
                ),
            )

    # 8. Sort alerts by severity
    result = pd.DataFrame(alerts, columns=ALERT_COLUMNS)

    severity_order = {
        "Critical": 0,
        "High": 1,
        "Medium": 2,
        "Info": 3,
    }

    if not result.empty:
        result["_priority"] = result["severity"].map(severity_order)

        result = (
            result.sort_values("_priority")
            .drop(columns="_priority")
            .reset_index(drop=True)
        )

    return result
