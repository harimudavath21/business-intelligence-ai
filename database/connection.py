"""SQLAlchemy database engine, session management, and initialization."""

from __future__ import annotations

import logging
import os

from sqlalchemy import create_engine, event
from sqlalchemy.orm import declarative_base, sessionmaker

from config.settings import get_settings

logger = logging.getLogger(__name__)
settings = get_settings()
DATABASE_URL = settings.DATABASE_URL

if (os.getenv("VERCEL") or os.getenv("VERCEL_ENV")) and DATABASE_URL.startswith("sqlite"):
    logger.warning(
        "Running on Vercel without PostgreSQL DATABASE_URL; using ephemeral SQLite at %s. "
        "Configure a managed PostgreSQL DATABASE_URL for persistent storage.",
        DATABASE_URL,
    )

connect_args = {}
if DATABASE_URL.startswith("sqlite"):
    connect_args = {"check_same_thread": False}

engine = create_engine(
    DATABASE_URL,
    connect_args=connect_args,
    pool_pre_ping=True,
)

if DATABASE_URL.startswith("sqlite"):

    @event.listens_for(engine, "connect")
    def _set_sqlite_pragma(dbapi_connection, _connection_record):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()


SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()


def get_db():
    """FastAPI dependency yielding a scoped SQLAlchemy session."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def init_database() -> None:
    """Create all registered ORM tables if they do not already exist."""
    import database.models  # noqa: F401

    Base.metadata.create_all(bind=engine)
