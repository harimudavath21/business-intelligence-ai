from datetime import datetime

import pandas as pd


INDIAN_EVENTS = [
    ("Republic Day", 1, 26, 0.10),
    ("Holi", 3, 14, 0.12),
    ("Independence Day", 8, 15, 0.08),
    ("Diwali", 10, 20, 0.30),
    ("Christmas", 12, 25, 0.20),
]


def event_adjustment(date, country="India", events=None):
    """Return a multiplicative forecast adjustment for a date."""
    date = pd.Timestamp(date).normalize()
    adjustment = 1.0

    country = (country or "India").strip().lower()
    if country in {"india", "ind"}:
        for title, month, day, impact in INDIAN_EVENTS:
            if date.month == month and abs(date.day - day) <= 2:
                adjustment *= 1.0 + impact

    for event in events or []:
        start = pd.Timestamp(event["start_date"]).normalize()
        end = pd.Timestamp(event["end_date"]).normalize()
        if start <= date <= end:
            adjustment *= 1.0 + max(-1.0, float(event["expected_impact"]) / 100)

    month_adjustments = {
        1: 0.03,
        3: 0.04,
        4: 0.03,
        10: 0.08,
        11: 0.12,
        12: 0.10,
    }
    adjustment *= 1.0 + month_adjustments.get(date.month, 0.0)
    return adjustment


def apply_event_forecast(predictions, country="India", events=None):
    result = predictions.copy()
    result["date"] = pd.to_datetime(result["date"])
    if "predicted_revenue" in result:
        result["base_predicted_revenue"] = result["predicted_revenue"]
        result["event_multiplier"] = result["date"].apply(
            lambda value: event_adjustment(value, country, events)
        )
        result["predicted_revenue"] = (
            result["base_predicted_revenue"] * result["event_multiplier"]
        ).round(2)
    if "predicted_quantity" in result:
        result["base_predicted_quantity"] = result["predicted_quantity"]
        result["event_multiplier"] = result["date"].apply(
            lambda value: event_adjustment(value, country, events)
        )
        result["predicted_quantity"] = (
            result["base_predicted_quantity"] * result["event_multiplier"]
        ).round(2)
        if "predicted_revenue" in result:
            result["predicted_revenue"] = (
                result["predicted_revenue"] * result["event_multiplier"]
            ).round(2)
    return result
