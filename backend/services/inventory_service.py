"""Intelligent inventory monitoring, valuation, turnover, and reorder recommendations."""

from __future__ import annotations

from typing import Any

import pandas as pd
from sqlalchemy.orm import Session

from backend.services.data_loader import (
    load_inventory_df,
    load_products_df,
    load_sales_df,
)
from database.models import Business


def compute_inventory_intelligence(
    db: Session,
    business: Business,
    lead_time_override: int | None = None,
) -> dict[str, Any]:
    """Combine stock levels, sales velocity, and lead time into reorder intelligence."""
    products_df = load_products_df(db, business.id)
    sales_df = load_sales_df(db, business.id)
    movements_df = load_inventory_df(db, business.id)

    # Calculate per-product daily sales velocity over recent 30 days (or available span)
    velocity_map: dict[str, float] = {}
    units_30d_map: dict[str, float] = {}
    cogs_total = 0.0

    if not sales_df.empty:
        s_df = sales_df.copy()
        s_df["order_dt"] = pd.to_datetime(s_df["order_date"])
        max_d = s_df["order_dt"].max()
        min_d = s_df["order_dt"].min()
        window_days = min(30, max(1, (max_d - min_d).days + 1))
        cutoff = max_d - pd.Timedelta(days=window_days - 1)
        recent_sales = s_df[s_df["order_dt"] >= cutoff]

        grouped_vel = recent_sales.groupby("product_id")["quantity"].sum()
        for pid, qty in grouped_vel.items():
            units_30d_map[str(pid)] = float(qty)
            velocity_map[str(pid)] = float(qty) / float(window_days)

        cogs_total = float((s_df["cost_price"] * s_df["quantity"]).sum())

    if products_df.empty:
        return {
            "summary": {
                "total_skus": 0,
                "out_of_stock_count": 0,
                "critical_count": 0,
                "low_stock_count": 0,
                "overstocked_count": 0,
                "optimal_count": 0,
                "total_inventory_value": 0.0,
                "estimated_retail_value": 0.0,
                "inventory_turnover": 0.0,
            },
            "items": [],
            "alerts": [],
            "movements": movements_df.to_dict(orient="records") if not movements_df.empty else [],
        }

    items: list[dict[str, Any]] = []
    alerts: list[dict[str, Any]] = []
    total_cost_value = 0.0
    total_retail_value = 0.0

    for _, row in products_df.iterrows():
        pid = str(row["product_id"])
        pname = str(row["product_name"])
        category = str(row["category"])
        current_stock = float(row["current_stock"])
        min_stock = float(row["minimum_stock"])
        max_stock = float(row["maximum_stock"])
        purchase_price = float(row["purchase_price"])
        selling_price = float(row["selling_price"])
        lead_time = int(lead_time_override or row["lead_time"] or business.default_lead_time_days)

        daily_velocity = round(velocity_map.get(pid, 0.0), 3)
        days_until_stockout = (
            round(current_stock / daily_velocity, 1)
            if daily_velocity > 0.001
            else (0.0 if current_stock <= 0 else 999.0)
        )

        # Target coverage = lead_time + 14 days safety buffer + minimum_stock floor
        reorder_point = round((daily_velocity * lead_time) + min_stock, 1)
        target_stock = max(min_stock * 2.0, daily_velocity * (lead_time + 14) + min_stock)
        recommended_reorder_qty = round(max(0.0, target_stock - current_stock), 0)

        stock_cost_val = round(current_stock * purchase_price, 2)
        stock_retail_val = round(current_stock * selling_price, 2)
        total_cost_value += stock_cost_val
        total_retail_value += stock_retail_val

        # Status classification
        if current_stock <= 0:
            status = "Out of Stock"
            priority = 1
            action = f"Order {int(max(min_stock * 2, recommended_reorder_qty))} units immediately"
        elif days_until_stockout <= lead_time or current_stock <= min_stock * 0.6:
            status = "Critical"
            priority = 2
            action = f"Expedite reorder of {int(max(1, recommended_reorder_qty))} units (stockout before {lead_time}d lead time)"
        elif current_stock <= max(min_stock, reorder_point):
            status = "Low Stock"
            priority = 3
            action = f"Schedule reorder of {int(max(1, recommended_reorder_qty))} units"
        elif current_stock > max_stock or (daily_velocity > 0 and days_until_stockout > 90 and current_stock > min_stock * 3):
            status = "Overstocked"
            priority = 4
            recommended_reorder_qty = 0.0
            action = "Pause replenishment & run bundle promotion"
        else:
            status = "Optimal"
            priority = 5
            recommended_reorder_qty = 0.0
            action = "Healthy stock coverage"

        item = {
            "product_id": pid,
            "product_name": pname,
            "category": category,
            "supplier": row["supplier"],
            "current_stock": round(current_stock, 1),
            "minimum_stock": round(min_stock, 1),
            "maximum_stock": round(max_stock, 1),
            "lead_time_days": lead_time,
            "daily_sales_velocity": round(daily_velocity, 2),
            "units_sold_recent_window": round(units_30d_map.get(pid, 0.0), 1),
            "days_until_stockout": days_until_stockout,
            "reorder_point": reorder_point,
            "recommended_reorder_qty": int(recommended_reorder_qty),
            "stock_value": stock_cost_val,
            "retail_value": stock_retail_val,
            "status": status,
            "priority": priority,
            "recommended_action": action,
        }
        items.append(item)
        if status != "Optimal":
            alerts.append(item)

    items.sort(key=lambda x: (x["priority"], x["days_until_stockout"]))
    alerts.sort(key=lambda x: (x["priority"], x["days_until_stockout"]))

    turnover = round(cogs_total / total_cost_value, 2) if total_cost_value > 0 else 0.0

    mov_records = []
    if not movements_df.empty:
        mov_copy = movements_df.copy()
        mov_copy["transaction_date"] = mov_copy["transaction_date"].astype(str)
        mov_records = mov_copy.head(200).to_dict(orient="records")

    return {
        "summary": {
            "total_skus": len(items),
            "out_of_stock_count": sum(1 for i in items if i["status"] == "Out of Stock"),
            "critical_count": sum(1 for i in items if i["status"] == "Critical"),
            "low_stock_count": sum(1 for i in items if i["status"] == "Low Stock"),
            "overstocked_count": sum(1 for i in items if i["status"] == "Overstocked"),
            "optimal_count": sum(1 for i in items if i["status"] == "Optimal"),
            "total_inventory_value": round(total_cost_value, 2),
            "estimated_retail_value": round(total_retail_value, 2),
            "inventory_turnover": turnover,
        },
        "items": items,
        "alerts": alerts,
        "movements": mov_records,
    }
