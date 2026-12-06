
import json
import os
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

import streamlit as st
from dotenv import load_dotenv

if not hasattr(st, "cache"):
    st.cache = st.cache_data

from streamlit_cookies_manager import EncryptedCookieManager


# --------------------------------------------------
# ENVIRONMENT CONFIGURATION
# --------------------------------------------------

ROOT_DIR = Path(__file__).resolve().parents[1]
load_dotenv(ROOT_DIR / ".env")

vercel_url = os.getenv("VERCEL_URL", "").strip()
default_api_url = (
    f"https://{vercel_url}/api"
    if vercel_url
    else "http://127.0.0.1:8000"
)
API_BASE_URL = os.getenv(
    "API_BASE_URL",
    default_api_url,
).rstrip("/")

COOKIE_PASSWORD = os.getenv("COOKIE_PASSWORD")

if not COOKIE_PASSWORD:
    raise RuntimeError(
        "COOKIE_PASSWORD is missing. Add it to your project .env file."
    )


# --------------------------------------------------
# ENCRYPTED COOKIE MANAGER
# --------------------------------------------------

cookies = EncryptedCookieManager(
    prefix="business_intelligence_ai/",
    password=COOKIE_PASSWORD,
)


def ensure_cookies_ready():
    """Report whether the browser cookie manager is initialized."""
    return bool(cookies.ready())


# --------------------------------------------------
# API REQUEST
# --------------------------------------------------

def api_request(endpoint, method="GET", data=None, token=None):
    """Send a request to the FastAPI backend."""

    url = f"{API_BASE_URL}{endpoint}"

    headers = {
        "Content-Type": "application/json"
    }

    if token:
        headers["Authorization"] = f"Bearer {token}"

    body = None

    if data is not None:
        body = json.dumps(data).encode("utf-8")

    request = Request(
        url,
        data=body,
        headers=headers,
        method=method,
    )

    try:
        with urlopen(request, timeout=10) as response:
            response_data = response.read().decode("utf-8")
            return json.loads(response_data) if response_data else {}

    except HTTPError as exc:
        try:
            error_data = json.loads(
                exc.read().decode("utf-8")
            )
            message = error_data.get(
                "detail",
                "Request failed."
            )
        except Exception:
            message = "Request failed."

        raise ValueError(str(message)) from exc

    except URLError as exc:
        raise ConnectionError(
            "Cannot connect to the backend. "
            "Make sure FastAPI is running at "
            f"{API_BASE_URL}."
        ) from exc


# --------------------------------------------------
# SAVE LOGIN
# --------------------------------------------------

def save_login(login_data):
    """Save login in session state and encrypted browser cookie."""
    cookies_ready = ensure_cookies_ready()

    token = login_data["access_token"]

    st.session_state["access_token"] = token
    st.session_state["current_user"] = login_data["user"]

    if cookies_ready:
        cookies["access_token"] = token
        cookies.save()


# --------------------------------------------------
# CLEAR LOGIN
# --------------------------------------------------

def clear_login():
    """Clear authentication and user-specific session data."""
    cookies_ready = ensure_cookies_ready()

    # Remove persistent browser authentication.
    if cookies_ready:
        cookies["access_token"] = ""
        cookies.save()

    keys_to_clear = [
        "access_token",
        "current_user",
        "sales_df",
        "sales_forecast",
        "evaluation_metrics",
        "evaluation_comparison",
        "product_forecast",
        "inventory_report",
        "inventory_report_business_id",
        "inventory_settings",
        "business_alerts",
        "business_alerts_signature",
        "notification_sync_signature",
        "show_delete_account",
        "selected_business_id",
        "selected_business",
        "business_selector",
        "sales_business_id",
    ]

    for key in keys_to_clear:
        st.session_state.pop(key, None)


# --------------------------------------------------
# RESTORE AND VALIDATE LOGIN
# --------------------------------------------------

def get_authenticated_user():
    """Restore the browser token and validate it with FastAPI."""
    cookies_ready = ensure_cookies_ready()

    # First check the current Streamlit session.
    token = st.session_state.get("access_token")

    # Restore the token after a browser refresh.
    if not token and cookies_ready:
        token = cookies.get("access_token")

    if not token:
        return None

    try:
        user = api_request(
            "/auth/me",
            method="GET",
            token=token,
        )

        st.session_state["access_token"] = token
        st.session_state["current_user"] = user

        return user

    except (ValueError, ConnectionError):
        clear_login()
        return None


# --------------------------------------------------
# LOGIN AND REGISTRATION PAGE
# --------------------------------------------------

def render_auth_page():
    """Display login and self-registration forms."""

    st.title("Business Intelligence AI")

    st.caption(
        "Sign in to manage your business and access "
        "AI-powered insights."
    )

    login_tab, register_tab = st.tabs(
        ["Login", "Create Account"]
    )

    with login_tab:

        st.subheader("Welcome back")

        with st.form("login_form"):

            email = st.text_input(
                "Email address",
                key="login_email",
            )

            password = st.text_input(
                "Password",
                type="password",
                key="login_password",
            )

            submitted = st.form_submit_button(
                "Login",
                type="primary",
                use_container_width=True,
            )

        if submitted:

            if not email.strip() or not password:
                st.error("Enter both your email and password.")

            else:
                try:
                    result = api_request(
                        "/auth/login",
                        method="POST",
                        data={
                            "email": email.strip(),
                            "password": password,
                        },
                    )

                    save_login(result)

                    st.success("Login successful.")
                    st.rerun()

                except (ValueError, ConnectionError) as exc:
                    st.error(str(exc))

        with st.expander("Forgot password?"):

            st.caption(
                "Request a six-digit verification code by email. "
                "The code expires after 5 minutes."
            )

            with st.form("forgot_password_form"):
                recovery_email = st.text_input(
                    "Email address",
                    key="recovery_email",
                )
                request_otp = st.form_submit_button(
                    "Send verification code",
                    type="primary",
                    width="stretch",
                )

            if request_otp:
                if not recovery_email.strip():
                    st.error("Enter your email address.")
                else:
                    try:
                        result = api_request(
                            "/auth/forgot-password",
                            method="POST",
                            data={"email": recovery_email.strip()},
                        )
                        st.success(result["message"])
                    except (ValueError, ConnectionError) as exc:
                        st.error(str(exc))

            with st.form("reset_password_form"):
                reset_email = st.text_input(
                    "Email address",
                    key="reset_email",
                )
                reset_otp = st.text_input(
                    "Six-digit verification code",
                    max_chars=6,
                    key="reset_otp",
                )
                new_password = st.text_input(
                    "New password",
                    type="password",
                    key="new_password",
                )
                confirm_new_password = st.text_input(
                    "Confirm new password",
                    type="password",
                    key="confirm_new_password",
                )
                reset_submitted = st.form_submit_button(
                    "Reset password",
                    type="primary",
                    width="stretch",
                )

            if reset_submitted:
                if not reset_email.strip():
                    st.error("Enter your email address.")
                elif len(reset_otp) != 6 or not reset_otp.isdigit():
                    st.error("Enter the six-digit verification code.")
                elif len(new_password) < 8:
                    st.error("Password must contain at least 8 characters.")
                elif new_password != confirm_new_password:
                    st.error("The passwords do not match.")
                else:
                    try:
                        result = api_request(
                            "/auth/reset-password",
                            method="POST",
                            data={
                                "email": reset_email.strip(),
                                "otp": reset_otp,
                                "new_password": new_password,
                            },
                        )
                        st.success(result["message"])
                    except (ValueError, ConnectionError) as exc:
                        st.error(str(exc))

    with register_tab:

        st.subheader("Create your owner account")

        with st.form("register_form"):

            full_name = st.text_input("Full name")
            register_email = st.text_input("Email address")

            register_password = st.text_input(
                "Password",
                type="password",
            )

            confirm_password = st.text_input(
                "Confirm password",
                type="password",
            )

            register_submitted = st.form_submit_button(
                "Create Account",
                type="primary",
                use_container_width=True,
            )

        if register_submitted:

            if not full_name.strip():
                st.error("Enter your full name.")

            elif not register_email.strip():
                st.error("Enter your email address.")

            elif len(register_password) < 8:
                st.error(
                    "Password must contain at least 8 characters."
                )

            elif register_password != confirm_password:
                st.error("The passwords do not match.")

            else:
                try:
                    api_request(
                        "/auth/register",
                        method="POST",
                        data={
                            "full_name": full_name.strip(),
                            "email": register_email.strip(),
                            "password": register_password,
                        },
                    )

                    result = api_request(
                        "/auth/login",
                        method="POST",
                        data={
                            "email": register_email.strip(),
                            "password": register_password,
                        },
                    )

                    save_login(result)

                    st.success("Account created successfully.")
                    st.rerun()

                except (ValueError, ConnectionError) as exc:
                    st.error(str(exc))


# --------------------------------------------------
# LOGIN PROTECTION
# --------------------------------------------------

def require_login():
    """Block access unless the user is authenticated."""

    user = get_authenticated_user()

    if not user:
        st.warning("Please log in to access this page.")
        st.info(
            "Return to the main application page to log in."
        )
        st.stop()

    with st.sidebar:

        st.divider()

        st.write(
            f"Logged in as **{user['full_name']}**"
        )

        st.caption(user["email"])

        if st.button(
            "Logout",
            use_container_width=True,
        ):
            clear_login()
            st.rerun()

        if user.get("role") == "owner":

            with st.expander("Delete Account"):

                st.warning(
                    "This permanently deletes your customer account. "
                    "You will be logged out and will not be able "
                    "to sign in with this account again."
                )

                with st.form("delete_account_form"):

                    delete_password = st.text_input(
                        "Enter your current password",
                        type="password",
                        key="delete_account_password",
                    )

                    confirm_delete = st.checkbox(
                        "I understand that this action is permanent.",
                        key="confirm_delete_account",
                    )

                    delete_submitted = st.form_submit_button(
                        "Permanently Delete My Account",
                        type="primary",
                        use_container_width=True,
                    )

                if delete_submitted:

                    if not delete_password:
                        st.error("Enter your current password.")

                    elif not confirm_delete:
                        st.error(
                            "Please confirm that you understand "
                            "the account will be permanently deleted."
                        )

                    else:

                        token = st.session_state.get(
                            "access_token"
                        )

                        try:
                            result = api_request(
                                "/auth/me",
                                method="DELETE",
                                data={
                                    "password": delete_password
                                },
                                token=token,
                            )

                            clear_login()

                            st.success(
                                result.get(
                                    "message",
                                    "Your account has been deleted.",
                                )
                            )

                            st.rerun()

                        except (ValueError, ConnectionError) as exc:
                            st.error(str(exc))
