"""Centralized application settings loaded from environment variables."""

from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path

from dotenv import load_dotenv
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT_DIR = Path(__file__).resolve().parents[1]
load_dotenv(ROOT_DIR / ".env")


def _default_database_url() -> str:
    env_url = os.getenv("DATABASE_URL", "").strip()
    if env_url:
        return env_url
    if os.getenv("VERCEL") or os.getenv("VERCEL_ENV"):
        tmp_db = Path("/tmp/business_intelligence.db")
        return f"sqlite:///{tmp_db.as_posix()}"
    db_path = ROOT_DIR / "database" / "business_intelligence.db"
    db_path.parent.mkdir(parents=True, exist_ok=True)
    return f"sqlite:///{db_path.as_posix()}"


class Settings(BaseSettings):
    """Runtime settings for API, database, authentication, and ML modules."""

    model_config = SettingsConfigDict(
        env_file=str(ROOT_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    APP_NAME: str = "business-intelligence-ai prediction platform"
    APP_ENV: str = "development"
    LOG_LEVEL: str = "INFO"

    API_HOST: str = "127.0.0.1"
    API_PORT: int = 8000
    API_BASE_URL: str = "http://127.0.0.1:8000"
    ALLOWED_ORIGINS: str = "http://localhost:8501,http://127.0.0.1:8501"

    DATABASE_URL: str = Field(default_factory=_default_database_url)

    JWT_SECRET_KEY: str = Field(
        default="dev-only-insecure-secret-change-in-production-32chars"
    )
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 720

    MODEL_ARTIFACTS_DIR: str = str(ROOT_DIR / "ml" / "models" / "artifacts")
    RAW_DATA_DIR: str = str(ROOT_DIR / "data" / "raw")
    PROCESSED_DATA_DIR: str = str(ROOT_DIR / "data" / "processed")
    SAMPLE_DATA_DIR: str = str(ROOT_DIR / "data" / "sample")

    DEFAULT_LEAD_TIME_DAYS: int = 7
    MIN_FORECAST_HISTORY_DAYS: int = 30
    MAX_UPLOAD_SIZE_MB: int = 25

    @property
    def cors_origins(self) -> list[str]:
        """Parse comma-separated CORS origins."""
        return [o.strip() for o in self.ALLOWED_ORIGINS.split(",") if o.strip()]

    @property
    def is_production(self) -> bool:
        """Return True when running in production environment."""
        return self.APP_ENV.lower() in {"prod", "production"}


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return cached settings instance."""
    return Settings()
