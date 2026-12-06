CAPACITY_INDUSTRIES = {
    "Restaurant",
    "Hotel",
    "Healthcare",
    "Pharmacy",
    "Education",
    "Transportation",
}


def build_industry_recommendations(industry, business_type, inventory_report=None):
    industry = (industry or "").strip()
    business_type = (business_type or "").strip()

    recommendations = []
    if industry in {"Retail", "E-commerce", "Fashion", "Wholesale"}:
        recommendations.append(
            "Review products with urgent, low, or no recent-sales stock statuses."
        )
        recommendations.append(
            "Place replenishment orders before expected stock runs out."
        )
    elif industry in CAPACITY_INDUSTRIES:
        recommendations.append(
            "Forecast demand for staffing, appointments, table, room, or fleet capacity."
        )
        recommendations.append(
            "Prepare capacity for periods with above-average historical demand."
        )
    elif industry in {"Manufacturing"}:
        recommendations.append(
            "Align raw-material purchasing and production capacity with product forecasts."
        )
    else:
        recommendations.append(
            "Track demand, capacity, staffing, and procurement indicators by business period."
        )

    if inventory_report is not None and not inventory_report.empty:
        urgent = int(
            inventory_report["stock_status"].isin(
                ["Out of stock", "Reorder urgently", "Low stock"]
            ).sum()
        )
        if urgent:
            recommendations.append(
                f"Immediate review is recommended for {urgent} inventory products."
            )

    return recommendations
