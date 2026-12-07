"""Generate realistic 14-month retail/grocery demonstration datasets."""

from __future__ import annotations

from datetime import date, timedelta
from pathlib import Path

import numpy as np
import pandas as pd

SAMPLE_DIR = Path(__file__).resolve().parent

PRODUCT_CATALOG = [
    {
        "product_id": "SKU-101",
        "product_name": "Organic Whole Milk 1L",
        "category": "Dairy & Bakery",
        "purchase_price": 2.40,
        "selling_price": 3.99,
        "current_stock": 28,
        "minimum_stock": 40,
        "maximum_stock": 240,
        "supplier": "MeadowFresh Farms",
        "lead_time": 3,
        "base_daily_qty": 16,
        "trend": 0.0008,
        "weekend_boost": 1.35,
    },
    {
        "product_id": "SKU-102",
        "product_name": "Artisan Sourdough Loaf",
        "category": "Dairy & Bakery",
        "purchase_price": 2.10,
        "selling_price": 4.75,
        "current_stock": 0,
        "minimum_stock": 25,
        "maximum_stock": 140,
        "supplier": "Golden Crust Bakery",
        "lead_time": 2,
        "base_daily_qty": 11,
        "trend": 0.0012,
        "weekend_boost": 1.55,
    },
    {
        "product_id": "SKU-103",
        "product_name": "Greek Yogurt 500g",
        "category": "Dairy & Bakery",
        "purchase_price": 1.95,
        "selling_price": 3.80,
        "current_stock": 75,
        "minimum_stock": 25,
        "maximum_stock": 180,
        "supplier": "MeadowFresh Farms",
        "lead_time": 4,
        "base_daily_qty": 9,
        "trend": 0.0006,
        "weekend_boost": 1.20,
    },
    {
        "product_id": "SKU-201",
        "product_name": "Hass Avocados (3 Pack)",
        "category": "Fresh Produce",
        "purchase_price": 2.60,
        "selling_price": 4.99,
        "current_stock": 18,
        "minimum_stock": 30,
        "maximum_stock": 180,
        "supplier": "GreenValley Produce",
        "lead_time": 3,
        "base_daily_qty": 12,
        "trend": 0.0015,
        "weekend_boost": 1.40,
    },
    {
        "product_id": "SKU-202",
        "product_name": "Organic Baby Spinach 250g",
        "category": "Fresh Produce",
        "purchase_price": 1.40,
        "selling_price": 3.20,
        "current_stock": 62,
        "minimum_stock": 25,
        "maximum_stock": 160,
        "supplier": "GreenValley Produce",
        "lead_time": 2,
        "base_daily_qty": 10,
        "trend": 0.0004,
        "weekend_boost": 1.15,
    },
    {
        "product_id": "SKU-203",
        "product_name": "Honeycrisp Apples 1kg",
        "category": "Fresh Produce",
        "purchase_price": 2.30,
        "selling_price": 4.50,
        "current_stock": 115,
        "minimum_stock": 30,
        "maximum_stock": 200,
        "supplier": "OrchardDirect Co.",
        "lead_time": 4,
        "base_daily_qty": 9,
        "trend": 0.0005,
        "weekend_boost": 1.25,
    },
    {
        "product_id": "SKU-301",
        "product_name": "Cold Brew Coffee 330ml",
        "category": "Beverages",
        "purchase_price": 1.65,
        "selling_price": 3.75,
        "current_stock": 22,
        "minimum_stock": 35,
        "maximum_stock": 220,
        "supplier": "RoastLab Imports",
        "lead_time": 5,
        "base_daily_qty": 13,
        "trend": 0.0022,
        "weekend_boost": 1.10,
    },
    {
        "product_id": "SKU-302",
        "product_name": "Sparkling Mineral Water 6-Pack",
        "category": "Beverages",
        "purchase_price": 3.10,
        "selling_price": 6.49,
        "current_stock": 420,
        "minimum_stock": 40,
        "maximum_stock": 250,
        "supplier": "Alpine Springs",
        "lead_time": 6,
        "base_daily_qty": 7,
        "trend": 0.0002,
        "weekend_boost": 1.30,
    },
    {
        "product_id": "SKU-303",
        "product_name": "Fresh Pressed Orange Juice 1L",
        "category": "Beverages",
        "purchase_price": 2.80,
        "selling_price": 5.60,
        "current_stock": 48,
        "minimum_stock": 25,
        "maximum_stock": 150,
        "supplier": "CitrusGroves Ltd",
        "lead_time": 3,
        "base_daily_qty": 8,
        "trend": 0.0007,
        "weekend_boost": 1.45,
    },
    {
        "product_id": "SKU-401",
        "product_name": "Extra Virgin Olive Oil 750ml",
        "category": "Pantry Staples",
        "purchase_price": 7.50,
        "selling_price": 14.99,
        "current_stock": 55,
        "minimum_stock": 15,
        "maximum_stock": 120,
        "supplier": "Mediterranean Foods",
        "lead_time": 10,
        "base_daily_qty": 4,
        "trend": 0.0009,
        "weekend_boost": 1.25,
    },
    {
        "product_id": "SKU-402",
        "product_name": "Aged Basmati Rice 2kg",
        "category": "Pantry Staples",
        "purchase_price": 3.80,
        "selling_price": 7.90,
        "current_stock": 95,
        "minimum_stock": 20,
        "maximum_stock": 160,
        "supplier": "GrainCraft Distributors",
        "lead_time": 7,
        "base_daily_qty": 6,
        "trend": 0.0005,
        "weekend_boost": 1.35,
    },
    {
        "product_id": "SKU-403",
        "product_name": "Classic Tomato Soup Can 400g",
        "category": "Pantry Staples",
        "purchase_price": 0.90,
        "selling_price": 2.10,
        "current_stock": 310,
        "minimum_stock": 25,
        "maximum_stock": 180,
        "supplier": "Harvest Pantry",
        "lead_time": 7,
        "base_daily_qty": 4,
        "trend": -0.0014,
        "weekend_boost": 0.95,
    },
    {
        "product_id": "SKU-501",
        "product_name": "Roasted Sea Salt Almonds 200g",
        "category": "Snacks & Confectionery",
        "purchase_price": 3.20,
        "selling_price": 6.80,
        "current_stock": 14,
        "minimum_stock": 20,
        "maximum_stock": 140,
        "supplier": "NutriSnack Co.",
        "lead_time": 5,
        "base_daily_qty": 7,
        "trend": 0.0014,
        "weekend_boost": 1.25,
    },
    {
        "product_id": "SKU-502",
        "product_name": "70% Dark Chocolate Bar 100g",
        "category": "Snacks & Confectionery",
        "purchase_price": 1.50,
        "selling_price": 3.60,
        "current_stock": 88,
        "minimum_stock": 25,
        "maximum_stock": 200,
        "supplier": "Cacao Artisans",
        "lead_time": 5,
        "base_daily_qty": 9,
        "trend": 0.0010,
        "weekend_boost": 1.50,
    },
    {
        "product_id": "SKU-503",
        "product_name": "Kettle Cooked Truffle Chips 150g",
        "category": "Snacks & Confectionery",
        "purchase_price": 1.75,
        "selling_price": 4.10,
        "current_stock": 42,
        "minimum_stock": 20,
        "maximum_stock": 160,
        "supplier": "NutriSnack Co.",
        "lead_time": 4,
        "base_daily_qty": 8,
        "trend": 0.0016,
        "weekend_boost": 1.65,
    },
    {
        "product_id": "SKU-601",
        "product_name": "Botanical Hand Wash 300ml",
        "category": "Household & Care",
        "purchase_price": 2.25,
        "selling_price": 5.25,
        "current_stock": 65,
        "minimum_stock": 15,
        "maximum_stock": 120,
        "supplier": "PureHome Essentials",
        "lead_time": 8,
        "base_daily_qty": 4,
        "trend": 0.0003,
        "weekend_boost": 1.15,
    },
]

PAYMENT_METHODS = ["UPI / Digital Wallet", "Credit Card", "Debit Card", "Cash"]
PAYMENT_WEIGHTS = [0.42, 0.28, 0.18, 0.12]


def generate_datasets(
    output_dir: Path = SAMPLE_DIR,
    end_date: date | None = None,
    days: int = 420,
    seed: int = 42,
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Generate consistent products, 14-month sales, and inventory movement DataFrames."""
    rng = np.random.default_rng(seed)
    output_dir.mkdir(parents=True, exist_ok=True)
    ref_end = end_date or date(2026, 12, 6)
    start_date = ref_end - timedelta(days=days - 1)

    products_df = pd.DataFrame(
        [
            {
                "product_id": p["product_id"],
                "product_name": p["product_name"],
                "category": p["category"],
                "purchase_price": p["purchase_price"],
                "selling_price": p["selling_price"],
                "current_stock": p["current_stock"],
                "minimum_stock": p["minimum_stock"],
                "maximum_stock": p["maximum_stock"],
                "supplier": p["supplier"],
                "lead_time": p["lead_time"],
            }
            for p in PRODUCT_CATALOG
        ]
    )

    sales_rows: list[dict] = []
    inventory_rows: list[dict] = []
    tx_counter = 10000
    inv_counter = 5000

    # Weekday multipliers (0=Mon .. 6=Sun) — Friday & Saturday peak, Tuesday softer
    weekday_profile = {
        0: 0.94,
        1: 0.88,
        2: 0.96,
        3: 1.03,
        4: 1.24,
        5: 1.38,
        6: 1.18,
    }

    for day_idx in range(days):
        current_day = start_date + timedelta(days=day_idx)
        wd = current_day.weekday()
        month = current_day.month

        # Subtle seasonal wave (summer beverages & Nov-Dec festive lift)
        seasonal_factor = 1.0 + 0.12 * np.sin(2 * np.pi * (day_idx / 365.0))
        if month in (11, 12):
            seasonal_factor *= 1.16
        elif month in (1, 2):
            seasonal_factor *= 0.92

        day_wd_mult = weekday_profile[wd]

        for prod in PRODUCT_CATALOG:
            trend_mult = max(0.35, 1.0 + prod["trend"] * day_idx)
            is_weekend = wd in (4, 5, 6)
            prod_wd_mult = prod["weekend_boost"] if is_weekend else 1.0

            mean_qty = (
                prod["base_daily_qty"]
                * trend_mult
                * seasonal_factor
                * (0.55 * day_wd_mult + 0.45 * prod_wd_mult)
            )
            daily_qty = int(max(0, rng.poisson(max(0.5, mean_qty))))
            if daily_qty == 0:
                continue

            # Split daily product demand into 1-3 realistic customer orders
            n_orders = 1 if daily_qty <= 4 else int(rng.integers(2, min(4, daily_qty) + 1))
            splits = rng.multinomial(daily_qty, np.ones(n_orders) / n_orders)

            for order_qty in splits:
                if order_qty <= 0:
                    continue
                tx_counter += 1
                unit_price = prod["selling_price"]
                cost_price = prod["purchase_price"]
                gross = float(order_qty) * unit_price
                discount_rate = float(rng.choice([0.0, 0.0, 0.0, 0.05, 0.10]))
                discount = round(gross * discount_rate, 2)
                total_amount = round(gross - discount, 2)
                payment = str(rng.choice(PAYMENT_METHODS, p=PAYMENT_WEIGHTS))

                sales_rows.append(
                    {
                        "transaction_id": f"TXN-{current_day.strftime('%Y%m%d')}-{tx_counter}",
                        "order_date": current_day.isoformat(),
                        "product_id": prod["product_id"],
                        "product_name": prod["product_name"],
                        "category": prod["category"],
                        "quantity": int(order_qty),
                        "unit_price": round(unit_price, 2),
                        "cost_price": round(cost_price, 2),
                        "discount": discount,
                        "total_amount": total_amount,
                        "payment_method": payment,
                    }
                )

        # Record weekly inventory replenishment & net stock movements for realism
        if day_idx % 14 == 0:
            for prod in PRODUCT_CATALOG:
                inv_counter += 1
                restock = int(max(10, prod["base_daily_qty"] * 12))
                sold_est = int(max(5, prod["base_daily_qty"] * 11))
                avail = max(0, int(prod["current_stock"] + (restock - sold_est) * 0.25))
                inventory_rows.append(
                    {
                        "inventory_id": f"INV-{inv_counter}",
                        "product_id": prod["product_id"],
                        "product_name": prod["product_name"],
                        "stock_in": restock,
                        "stock_out": sold_est,
                        "available_stock": avail,
                        "transaction_date": current_day.isoformat(),
                        "notes": "Scheduled bi-weekly warehouse cycle",
                    }
                )

    sales_df = pd.DataFrame(sales_rows)
    inventory_df = pd.DataFrame(inventory_rows)

    products_df.to_csv(output_dir / "products_sample.csv", index=False)
    sales_df.to_csv(output_dir / "retail_sales_sample.csv", index=False)
    inventory_df.to_csv(output_dir / "inventory_sample.csv", index=False)

    return products_df, sales_df, inventory_df


if __name__ == "__main__":
    p_df, s_df, i_df = generate_datasets()
    print(
        f"Generated sample data: {len(p_df)} products, {len(s_df)} sales rows, "
        f"{len(i_df)} inventory movements."
    )
