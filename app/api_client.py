"""HTTP client communicating with the FastAPI backend."""

from __future__ import annotations

import os
from typing import Any

import requests
import streamlit as st

from app.config import API_BASE_URL


def resolve_api_base_url() -> str:
    """Resolve FastAPI base URL from env, Streamlit secrets, or current Vercel host."""
    env_url = os.getenv("API_BASE_URL", "").strip()
    if env_url:
        if not env_url.startswith(("http://", "https://")):
            env_url = f"https://{env_url}"
        return env_url.rstrip("/")

    try:
        secret_url = str(st.secrets.get("API_BASE_URL", "")).strip()
        if secret_url:
            if not secret_url.startswith(("http://", "https://")):
                secret_url = f"https://{secret_url}"
            return secret_url.rstrip("/")
    except Exception:
        pass

    # Auto-detect deployed host on Vercel (routes /api/* to the FastAPI service)
    try:
        headers = st.context.headers
        host = (headers.get("x-forwarded-host") or headers.get("host") or "").strip()
        proto = (headers.get("x-forwarded-proto") or "https").strip()
        if host and not host.startswith(("localhost", "127.0.0.1")):
            return f"{proto}://{host}/api"
    except Exception:
        pass

    vercel_url = os.getenv("VERCEL_URL", "").strip()
    if vercel_url:
        return f"https://{vercel_url.lstrip('https://').lstrip('http://').rstrip('/')}/api"

    return API_BASE_URL


class ApiError(Exception):
    """Structured API error carrying HTTP status code and user-friendly message."""

    def __init__(self, message: str, status_code: int = 500):
        super().__init__(message)
        self.status_code = status_code


def _extract_error(resp: requests.Response) -> str:
    try:
        data = resp.json()
        if isinstance(data, dict):
            detail = data.get("detail")
            if isinstance(detail, list):
                msgs = [
                    f"{'.'.join(str(x) for x in err.get('loc', []))}: {err.get('msg')}"
                    for err in detail
                    if isinstance(err, dict)
                ]
                return "; ".join(msgs) or resp.text
            if detail:
                return str(detail)
    except ValueError:
        pass
    return resp.text or f"HTTP {resp.status_code}"


def api_request(
    path: str,
    method: str = "GET",
    token: str | None = None,
    params: dict[str, Any] | None = None,
    json_body: dict[str, Any] | None = None,
    data: dict[str, Any] | None = None,
    files: dict[str, Any] | None = None,
    timeout: int = 60,
    raw_response: bool = False,
) -> Any:
    """Execute a request against FastAPI and parse JSON or raw bytes."""
    base_url = resolve_api_base_url()
    url = f"{base_url}{path}"
    headers: dict[str, str] = {}
    auth_token = token or st.session_state.get("access_token")
    if auth_token:
        headers["Authorization"] = f"Bearer {auth_token}"

    bypass_secret = os.getenv("VERCEL_AUTOMATION_BYPASS_SECRET", "").strip()
    if bypass_secret:
        headers["x-vercel-protection-bypass"] = bypass_secret

    cleaned_params = (
        {k: v for k, v in params.items() if v is not None} if params else None
    )

    try:
        resp = requests.request(
            method=method.upper(),
            url=url,
            headers=headers,
            params=cleaned_params,
            json=json_body,
            data=data,
            files=files,
            timeout=timeout,
        )
    except requests.ConnectionError as exc:
        raise ApiError(
            f"Cannot connect to backend API at {base_url}. Ensure FastAPI is running.",
            status_code=503,
        ) from exc
    except requests.Timeout as exc:
        raise ApiError("Backend API request timed out.", status_code=504) from exc

    if resp.status_code >= 400:
        raise ApiError(_extract_error(resp), status_code=resp.status_code)

    if raw_response:
        return resp.content

    if not resp.content:
        return {}
    return resp.json()


def get_active_business() -> dict[str, Any] | None:
    """Return the currently selected business dictionary from session state."""
    return st.session_state.get("active_business")


def get_active_business_id() -> int | None:
    """Return the active business_id from session state."""
    biz = get_active_business()
    return int(biz["id"]) if biz and "id" in biz else None
