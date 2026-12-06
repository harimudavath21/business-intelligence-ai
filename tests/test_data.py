import pandas as pd
import pytest

from ingestion.validation import validate_sales_data
from ml.inventory import build_inventory_report
from ml.data_integrations import load_database_query
from ml.industry_intelligence import build_industry_recommendations
from ml.notification_channels import (
    send_email,
    send_sms,
    send_whatsapp,
)
from ml.notification_channels import whatsapp_provider_status


def make_sales():
    return pd.DataFrame({
        "date": ["2026-01-01", "2026-01-02"],
        "product_id": ["P1", "P1"],
        "product_name": ["Product 1", "Product 1"],
        "category": ["General", "General"],
        "quantity": [2, 3],
        "revenue": [200, 300],
    })


def test_validate_sales_data_accepts_valid_rows():
    sales = make_sales()
    sales["business_id"] = 1
    sales["store_id"] = "S1"
    sales["transaction_id"] = ["T1", "T2"]
    sales["unit_price"] = [100, 100]
    sales["discount"] = [0, 0]

    validated = validate_sales_data(sales)
    assert len(validated) == 2


def test_validate_sales_data_rejects_negative_discount():
    sales = make_sales()
    sales["business_id"] = 1
    sales["store_id"] = "S1"
    sales["transaction_id"] = ["T1", "T2"]
    sales["unit_price"] = [100, 100]
    sales["discount"] = [0, -1]

    with pytest.raises(ValueError, match="Invalid price or revenue"):
        validate_sales_data(sales)


def test_inventory_report_preserves_products_without_sales():
    sales = make_sales()
    inventory = pd.DataFrame({
        "product_id": ["P1", "P2"],
        "current_stock": [5, 10],
    })

    report = build_inventory_report(
        sales_df=sales,
        inventory_df=inventory,
        forecast_days=7,
        lead_time_days=3,
        safety_stock_days=2,
    )

    assert set(report["product_id"]) == {"P1", "P2"}
    assert report.loc[
        report["product_id"] == "P2",
        "stock_status",
    ].iloc[0] == "No recent sales"


def test_database_import_rejects_non_read_queries(monkeypatch):
    monkeypatch.setenv("EXTERNAL_DATABASE_URL", "sqlite:///database/business_intelligence.db")

    with pytest.raises(ValueError, match="read-only"):
        load_database_query(query="DELETE FROM sales")


def test_industry_recommendations_support_capacity_businesses():
    recommendations = build_industry_recommendations(
        "Restaurant",
        "Fine Dining",
    )

    assert any("staffing" in item.lower() for item in recommendations)


def test_notification_channels_report_missing_configuration(monkeypatch):
    for name in (
        "SMTP_HOST",
        "SMTP_USERNAME",
        "SMTP_PASSWORD",
        "SMS_API_URL",
        "SMS_API_KEY",
        "WHATSAPP_API_URL",
        "WHATSAPP_API_TOKEN",
    ):
        monkeypatch.delenv(name, raising=False)

    assert send_email("owner@example.com", "Test", "Test")[0] is False
    assert send_sms("+10000000000", "Test")[0] is False
    assert send_whatsapp("+10000000000", "Test")[0] is False


def test_twilio_sms_reports_missing_credentials(monkeypatch):
    monkeypatch.setenv("SMS_PROVIDER", "twilio")
    monkeypatch.delenv("TWILIO_ACCOUNT_SID", raising=False)
    monkeypatch.delenv("TWILIO_AUTH_TOKEN", raising=False)
    monkeypatch.delenv("TWILIO_FROM_PHONE", raising=False)

    success, detail = send_sms("+10000000000", "Low stock alert")

    assert success is False
    assert "not configured" in detail


def test_whatsapp_status_reports_missing_custom_credentials(monkeypatch):
    monkeypatch.delenv("WHATSAPP_PROVIDER", raising=False)
    monkeypatch.delenv("WHATSAPP_API_URL", raising=False)
    monkeypatch.delenv("WHATSAPP_API_TOKEN", raising=False)

    ready, provider_name, missing = whatsapp_provider_status()

    assert ready is False
    assert provider_name == "Custom WhatsApp API"
    assert missing == ["WHATSAPP_API_URL", "WHATSAPP_API_TOKEN"]
