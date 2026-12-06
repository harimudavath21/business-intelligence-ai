
import os
import re
import time
import json
import logging
import smtplib
import hmac

from contextlib import asynccontextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path

from dotenv import load_dotenv

from fastapi import (
    Depends,
    FastAPI,
    HTTPException,
    status,
)

from fastapi.middleware.cors import CORSMiddleware

from pydantic import BaseModel
from sqlalchemy.orm import Session
from sqlalchemy import text

from backend.auth import (
    create_access_token,
    generate_password_reset_otp,
    hash_password_reset_otp,
    hash_password,
    verify_password,
)

from backend.database import Base, engine, get_db

from backend.dependencies import (
    get_current_user,
    get_admin_user,
)

from backend.schemas import (
    AdminCreateUserRequest,
    ForgotPasswordRequest,
    LoginRequest,
    RegisterRequest,
    ResetPasswordRequest,
    TokenResponse,
    UserResponse,
)

# Import models so SQLAlchemy registers their tables.
from database.models import (
    User,
    Business,
    Notification,
    Sale,
    Inventory,
    BusinessEvent,
    SupplierOrder,
    NotificationSettings,
    PasswordResetOTP,
)

from ml.notification_channels import send_email

# Import Business Management router.
from backend.routes.business import router as business_router

# Import Notification router.
from backend.routes.notifications import router as notification_router

# Import Sales router.
from backend.routes.sales import router as sales_router
from backend.routes.inventory import router as inventory_router
from backend.routes.events import router as events_router


ROOT_DIR = Path(__file__).resolve().parents[1]
load_dotenv(ROOT_DIR / ".env")
logger = logging.getLogger(__name__)
PASSWORD_RESET_OTP_TTL = timedelta(minutes=5)
PASSWORD_RESET_RESEND_DELAY = timedelta(minutes=1)
PASSWORD_RESET_MAX_ATTEMPTS = 5


def as_utc(value: datetime) -> datetime:
    """Normalize SQLite's naive UTC datetimes and timezone-aware values."""
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


# ==========================================
# ACCOUNT DELETION SCHEMA
# ==========================================

class DeleteAccountRequest(BaseModel):
    password: str


# ==========================================
# HELPER FUNCTIONS
# ==========================================

def valid_email(email: str) -> bool:
    email = email.strip().lower()

    return bool(
        re.fullmatch(
            r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}",
            email,
        )
    )


def user_response(user: User) -> UserResponse:
    return UserResponse(
        id=user.id,
        full_name=user.full_name,
        email=user.email,
        role=user.role,
        is_active=user.is_active,
        created_at=user.created_at,
    )


# ==========================================
# ADMIN ACCOUNT INITIALIZATION
# ==========================================

def ensure_admin_account():
    """Create the initial administrator if configured in .env."""

    admin_email = os.getenv(
        "ADMIN_EMAIL", ""
    ).strip().lower()

    admin_password = os.getenv(
        "ADMIN_PASSWORD", ""
    )

    admin_name = os.getenv(
        "ADMIN_NAME",
        "Platform Administrator",
    )

    if not admin_email or not admin_password:
        print(
            "Admin account not configured. "
            "Set ADMIN_EMAIL and ADMIN_PASSWORD in .env."
        )
        return

    if not valid_email(admin_email):
        raise RuntimeError(
            "ADMIN_EMAIL is not a valid email address."
        )

    if len(admin_password) < 12:
        raise RuntimeError(
            "ADMIN_PASSWORD must contain at least 12 characters."
        )

    db = next(get_db())

    try:
        existing = db.query(User).filter(
            User.email == admin_email
        ).first()

        if existing:
            if existing.role != "admin":
                raise RuntimeError(
                    "Configured ADMIN_EMAIL already belongs to "
                    "a non-admin account."
                )
            return

        admin = User(
            full_name=admin_name,
            email=admin_email,
            password_hash=hash_password(admin_password),
            role="admin",
            is_active=True,
        )

        db.add(admin)
        db.commit()

        print(
            f"Initial admin account created: {admin_email}"
        )

    finally:
        db.close()


# ==========================================
# FASTAPI LIFESPAN
# ==========================================

@asynccontextmanager
async def lifespan(app: FastAPI):

    Base.metadata.create_all(bind=engine)

    ensure_admin_account()

    yield


# ==========================================
# FASTAPI APPLICATION
# ==========================================

app = FastAPI(
    title="Business Intelligence AI API",
    description=(
        "Authentication and business intelligence backend"
    ),
    version="1.0.0",
    lifespan=lifespan,
)


@app.middleware("http")
async def strip_vercel_api_prefix(request, call_next):
    """Expose the API below /api when routed through Vercel Services."""
    path = request.scope["path"]
    if path == "/api" or path.startswith("/api/"):
        request.scope["path"] = path[4:] or "/"
        raw_path = request.scope.get("raw_path")
        if raw_path:
            request.scope["raw_path"] = raw_path[4:] or b"/"
    return await call_next(request)


@app.middleware("http")
async def structured_request_logging(request, call_next):
    started = time.perf_counter()
    response = await call_next(request)
    duration_ms = round((time.perf_counter() - started) * 1000, 2)
    print(
        json.dumps({
            "event": "http_request",
            "method": request.method,
            "path": request.url.path,
            "status": response.status_code,
            "duration_ms": duration_ms,
        }),
        flush=True,
    )
    return response


# ==========================================
# CORS CONFIGURATION
# ==========================================

allowed_origins = [
    origin.strip()
    for origin in os.getenv("ALLOWED_ORIGINS", "").split(",")
    if origin.strip()
]

if not allowed_origins:
    allowed_origins = [
        "http://localhost:8000",
        "http://127.0.0.1:8000",
        "http://localhost:8501",
        "http://127.0.0.1:8501",
    ]

app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ==========================================
# REGISTER API ROUTERS
# ==========================================

app.include_router(business_router)
app.include_router(notification_router)
app.include_router(sales_router)
app.include_router(inventory_router)
app.include_router(events_router)


# ==========================================
# GENERAL ENDPOINTS
# ==========================================

@app.get("/")
def home():
    return {
        "message": "Business Intelligence AI API is running."
    }


@app.get("/health")
def health():
    return {
        "status": "healthy"
    }


@app.get("/ready")
def readiness(db: Session = Depends(get_db)):
    try:
        db.execute(text("SELECT 1"))
        return {"status": "ready", "database": "connected"}
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"Database unavailable: {type(exc).__name__}",
        ) from exc


# ==========================================
# USER REGISTRATION
# ==========================================

@app.post(
    "/auth/register",
    response_model=UserResponse,
    status_code=status.HTTP_201_CREATED,
)
def register(
    request: RegisterRequest,
    db: Session = Depends(get_db),
):
    email = request.email.strip().lower()
    full_name = request.full_name.strip()

    if not valid_email(email):
        raise HTTPException(
            status_code=400,
            detail="Please enter a valid email address.",
        )

    if not full_name:
        raise HTTPException(
            status_code=400,
            detail="Full name is required.",
        )

    existing = db.query(User).filter(
        User.email == email
    ).first()

    if existing:
        raise HTTPException(
            status_code=409,
            detail="An account with this email already exists.",
        )

    user = User(
        full_name=full_name,
        email=email,
        password_hash=hash_password(request.password),
        role="owner",
        is_active=True,
    )

    db.add(user)
    db.commit()
    db.refresh(user)

    return user_response(user)


# ==========================================
# USER LOGIN
# ==========================================

@app.post(
    "/auth/login",
    response_model=TokenResponse,
)
def login(
    request: LoginRequest,
    db: Session = Depends(get_db),
):
    email = request.email.strip().lower()

    user = db.query(User).filter(
        User.email == email
    ).first()

    if (
        not user
        or not verify_password(
            request.password,
            user.password_hash,
        )
    ):
        raise HTTPException(
            status_code=401,
            detail="Incorrect email or password.",
        )

    if not user.is_active:
        raise HTTPException(
            status_code=403,
            detail="Your account has been disabled.",
        )

    token = create_access_token(
        user_id=user.id,
        role=user.role,
    )

    return TokenResponse(
        access_token=token,
        user=user_response(user),
    )


# ==========================================
# PASSWORD RECOVERY
# ==========================================

@app.post(
    "/auth/forgot-password",
    status_code=status.HTTP_202_ACCEPTED,
)
def forgot_password(
    request: ForgotPasswordRequest,
    db: Session = Depends(get_db),
):
    """Email a short-lived reset code without disclosing account existence."""
    email = request.email.strip().lower()

    if not valid_email(email):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Please enter a valid email address.",
        )

    response = {
        "message": (
            "If an account exists for this email, "
            "a verification code has been sent."
        )
    }

    user = db.query(User).filter(User.email == email).first()
    if not user or not user.is_active:
        return response

    now = datetime.now(timezone.utc)
    existing_otp = db.query(PasswordResetOTP).filter(
        PasswordResetOTP.user_id == user.id
    ).first()

    if (
        existing_otp
        and now - as_utc(existing_otp.created_at)
        < PASSWORD_RESET_RESEND_DELAY
    ):
        return response

    otp = generate_password_reset_otp()
    try:
        sent, delivery_message = send_email(
            user.email,
            "Password reset verification code",
            (
                f"Your password reset code is {otp}.\n\n"
                "This code expires in 5 minutes and can only be used once. "
                "If you did not request a password reset, you can ignore "
                "this email."
            ),
        )
    except (OSError, smtplib.SMTPException, ValueError) as exc:
        logger.exception("Password reset email delivery failed.")
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Password recovery email is temporarily unavailable.",
        ) from exc

    if not sent:
        logger.error(
            "Password reset email could not be sent: %s",
            delivery_message,
        )
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Password recovery email is temporarily unavailable.",
        )

    if existing_otp:
        existing_otp.code_hash = hash_password_reset_otp(user.id, otp)
        existing_otp.created_at = now
        existing_otp.expires_at = now + PASSWORD_RESET_OTP_TTL
        existing_otp.failed_attempts = 0
    else:
        db.add(
            PasswordResetOTP(
                user_id=user.id,
                code_hash=hash_password_reset_otp(user.id, otp),
                created_at=now,
                expires_at=now + PASSWORD_RESET_OTP_TTL,
                failed_attempts=0,
            )
        )

    db.commit()
    return response


@app.post("/auth/reset-password")
def reset_password(
    request: ResetPasswordRequest,
    db: Session = Depends(get_db),
):
    """Verify a one-time reset code and replace the account password."""
    email = request.email.strip().lower()
    if not valid_email(email):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="The verification code is invalid or expired.",
        )

    reset_record = (
        db.query(PasswordResetOTP)
        .join(User)
        .filter(User.email == email)
        .first()
    )
    now = datetime.now(timezone.utc)

    if (
        not reset_record
        or reset_record.failed_attempts >= PASSWORD_RESET_MAX_ATTEMPTS
        or now >= as_utc(reset_record.expires_at)
    ):
        if reset_record:
            db.delete(reset_record)
            db.commit()
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="The verification code is invalid or expired.",
        )

    expected_hash = hash_password_reset_otp(
        reset_record.user_id,
        request.otp,
    )
    if not hmac.compare_digest(reset_record.code_hash, expected_hash):
        reset_record.failed_attempts += 1
        if reset_record.failed_attempts >= PASSWORD_RESET_MAX_ATTEMPTS:
            db.delete(reset_record)
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="The verification code is invalid or expired.",
        )

    user = reset_record.user
    user.password_hash = hash_password(request.new_password)
    db.delete(reset_record)
    db.commit()

    return {"message": "Your password has been reset. You can now log in."}


# ==========================================
# CURRENT USER ACCOUNT
# ==========================================

@app.get(
    "/auth/me",
    response_model=UserResponse,
)
def get_my_account(
    current_user: User = Depends(get_current_user),
):
    return user_response(current_user)


# ==========================================
# DELETE CUSTOMER ACCOUNT
# ==========================================

@app.delete("/auth/me")
def delete_my_account(
    request: DeleteAccountRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Permanently delete the authenticated owner's account."""

    if current_user.role != "owner":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only customer accounts can be deleted here.",
        )

    if not verify_password(
        request.password,
        current_user.password_hash,
    ):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="The password you entered is incorrect.",
        )

    db.delete(current_user)
    db.commit()

    return {
        "message": "Your account has been permanently deleted."
    }


# ==========================================
# ADMIN: CREATE OWNER ACCOUNT
# ==========================================

@app.post(
    "/admin/users",
    response_model=UserResponse,
    status_code=status.HTTP_201_CREATED,
)
def admin_create_owner(
    request: AdminCreateUserRequest,
    db: Session = Depends(get_db),
    admin: User = Depends(get_admin_user),
):
    email = request.email.strip().lower()
    full_name = request.full_name.strip()

    if not valid_email(email):
        raise HTTPException(
            status_code=400,
            detail="Please enter a valid email address.",
        )

    if not full_name:
        raise HTTPException(
            status_code=400,
            detail="Full name is required.",
        )

    existing = db.query(User).filter(
        User.email == email
    ).first()

    if existing:
        raise HTTPException(
            status_code=409,
            detail="An account with this email already exists.",
        )

    owner = User(
        full_name=full_name,
        email=email,
        password_hash=hash_password(request.password),
        role="owner",
        is_active=True,
    )

    db.add(owner)
    db.commit()
    db.refresh(owner)

    return user_response(owner)


# ==========================================
# ADMIN: LIST ALL USERS
# ==========================================

@app.get("/admin/users")
def list_users(
    db: Session = Depends(get_db),
    admin: User = Depends(get_admin_user),
):
    users = db.query(User).order_by(
        User.id
    ).all()

    return [
        user_response(user)
        for user in users
    ]
