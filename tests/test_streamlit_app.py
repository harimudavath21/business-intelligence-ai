"""Headless Streamlit UI verification using st.testing.v1.AppTest."""

from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace

from streamlit.testing.v1 import AppTest

from tests.conftest import register_owner

ROOT_DIR = Path(__file__).resolve().parents[1]


def test_streamlit_auth_landing_renders_cleanly():
    for entry in (ROOT_DIR / "app" / "main.py", ROOT_DIR / "main.py"):
        at = AppTest.from_file(entry, default_timeout=20).run()
        assert not at.exception, f"Exception on {entry}: {at.exception}"
        assert len(at.tabs) == 2

        # Submit empty login form -> shows validation error cleanly without crashing
        login_btn = [b for b in at.button if b.label == "Sign in"][0]
        login_btn.click().run()
        assert not at.exception
        assert len(at.error) >= 1


def test_streamlit_all_pages_render_authenticated(client, monkeypatch):
    """Verify every Streamlit page renders without errors against the real FastAPI backend."""
    owner = register_owner(client, email="ui@mart.com", business_name="UIMart")
    token = owner["access_token"]
    user = owner["user"]
    biz = user["businesses"][0]

    # Seed sample data via API
    load_resp = client.post(
        "/data/load-sample",
        params={"business_id": biz["id"]},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert load_resp.status_code == 200

    # Route requests.request directly to FastAPI TestClient in-process
    def _fake_requests_request(method, url, headers=None, params=None, json=None, data=None, files=None, timeout=60):
        path = "/" + url.split("://", 1)[-1].split("/", 1)[-1]
        resp = client.request(
            method=method,
            url=path,
            headers=headers,
            params=params,
            json=json,
            data=data,
            files=files,
        )
        return SimpleNamespace(
            status_code=resp.status_code,
            content=resp.content,
            text=resp.text,
            json=resp.json,
        )

    monkeypatch.setattr("app.api_client.requests.request", _fake_requests_request)

    app_entry = ROOT_DIR / "app" / "main.py"
    at = AppTest.from_file(app_entry, default_timeout=30)
    at.session_state["access_token"] = token
    at.session_state["user"] = user
    at.session_state["businesses"] = user["businesses"]
    at.session_state["active_business"] = biz
    at.run(timeout=30)
    assert not at.exception

    for page_path in [
        "pages/01_dashboard.py",
        "pages/02_sales_analytics.py",
        "pages/03_sales_forecasting.py",
        "pages/04_product_insights.py",
        "pages/05_inventory_intelligence.py",
        "pages/06_product_demand_forecasting.py",
        "pages/07_data_management.py",
        "pages/08_reports_and_exports.py",
        "pages/09_business_settings.py",
    ]:
        at.switch_page(page_path).run(timeout=45)
        assert not at.exception, f"Exception on {page_path}: {at.exception}"
