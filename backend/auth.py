
import os
import base64
import hashlib
import hmac
import secrets
from datetime import datetime, timedelta, timezone

import jwt
from dotenv import load_dotenv
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[1]
load_dotenv(ROOT_DIR / ".env")

JWT_SECRET_KEY = os.getenv("JWT_SECRET_KEY")

if not JWT_SECRET_KEY:
    raise RuntimeError(
        "JWT_SECRET_KEY is missing. Add it to your project .env file."
    )

JWT_ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 60
PASSWORD_RESET_OTP_LENGTH = 6


def generate_password_reset_otp() -> str:
    """Generate a zero-padded, cryptographically secure one-time code."""
    return f"{secrets.randbelow(10 ** PASSWORD_RESET_OTP_LENGTH):0{PASSWORD_RESET_OTP_LENGTH}d}"


def hash_password_reset_otp(user_id: int, otp: str) -> str:
    """Key the stored OTP digest so a database leak cannot reveal active codes."""
    message = f"password-reset:{user_id}:{otp}".encode("utf-8")
    return hmac.new(
        JWT_SECRET_KEY.encode("utf-8"),
        message,
        hashlib.sha256,
    ).hexdigest()


def hash_password(password: str) -> str:
    """Hash a password using Python's built-in scrypt algorithm."""

    salt = os.urandom(16)

    password_hash = hashlib.scrypt(
        password.encode("utf-8"),
        salt=salt,
        n=2**14,
        r=8,
        p=1,
        dklen=64,
    )

    salt_text = base64.b64encode(salt).decode("utf-8")
    hash_text = base64.b64encode(password_hash).decode("utf-8")

    return f"scrypt${salt_text}${hash_text}"


def verify_password(password: str, stored_hash: str) -> bool:
    """Verify a password against its stored scrypt hash."""

    try:
        algorithm, salt_text, hash_text = stored_hash.split("$")

        if algorithm != "scrypt":
            return False

        salt = base64.b64decode(salt_text)
        expected_hash = base64.b64decode(hash_text)

        actual_hash = hashlib.scrypt(
            password.encode("utf-8"),
            salt=salt,
            n=2**14,
            r=8,
            p=1,
            dklen=64,
        )

        return hmac.compare_digest(actual_hash, expected_hash)

    except (ValueError, TypeError):
        return False


def create_access_token(user_id: int, role: str) -> str:
    """Create a signed JWT access token."""

    now = datetime.now(timezone.utc)

    payload = {
        "sub": str(user_id),
        "role": role,
        "iat": now,
        "exp": now + timedelta(
            minutes=ACCESS_TOKEN_EXPIRE_MINUTES
        ),
    }

    return jwt.encode(
        payload,
        JWT_SECRET_KEY,
        algorithm=JWT_ALGORITHM,
    )


def decode_access_token(token: str):
    """Verify and decode a JWT token."""

    try:
        return jwt.decode(
            token,
            JWT_SECRET_KEY,
            algorithms=[JWT_ALGORITHM],
        )
    except jwt.InvalidTokenError:
        return None
