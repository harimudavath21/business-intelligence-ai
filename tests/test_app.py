from pathlib import Path

from streamlit.testing.v1 import AppTest


def test_logged_out_app_shows_authentication_tabs_without_errors():
    app_path = Path(__file__).resolve().parents[1] / "app" / "main.py"
    app = AppTest.from_file(str(app_path)).run(timeout=30)

    assert not app.exception
    assert [title.value for title in app.title] == ["Business Intelligence AI"]
    assert [tab.label for tab in app.tabs] == ["Login", "Create Account"]
    assert [expander.label for expander in app.expander] == ["Forgot password?"]
