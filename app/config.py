"""Frontend Streamlit configuration and constants."""

from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv

from config.currencies import (
    COUNTRY_TO_CURRENCY,
    CURRENCY_SYMBOLS,
    SUPPORTED_COUNTRIES,
    SUPPORTED_CURRENCIES as CURRENCIES,
    get_currency_symbol,
    resolve_currency,
)

ROOT_DIR = Path(__file__).resolve().parents[1]
load_dotenv(ROOT_DIR / ".env")

APP_TITLE = os.getenv("APP_NAME", "business-intelligence-ai prediction platform")
API_BASE_URL = os.getenv("API_BASE_URL", "http://127.0.0.1:8000").rstrip("/")

BUSINESS_CATEGORIES = [
    "Grocery Store",
    "Supermarket",
    "Quick Commerce / Dark Store",
    "Small Retail Shop",
    "E-Commerce / Online Retail",
    "Pharmacy & Essentials",
    "Specialty Food & Beverage",
    "General Merchandise",
]

PLOTLY_PALETTE = [
    "#1D4ED8",
    "#0D9488",
    "#D97706",
    "#7C3AED",
    "#DC2626",
    "#0284C7",
    "#475569",
]
