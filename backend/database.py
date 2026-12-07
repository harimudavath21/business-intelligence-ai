
import os
from urllib.parse import quote_plus
from pathlib import Path

from dotenv import load_dotenv
from sqlalchemy import create_engine
from sqlalchemy.orm import declarative_base, sessionmaker

ROOT_DIR = Path(__file__).resolve().parents[1]
load_dotenv(ROOT_DIR / ".env")

DATABASE_URL = os.getenv("DATABASE_URL")

cloud_sql_connection = os.getenv("CLOUD_SQL_CONNECTION_NAME")
postgres_db = os.getenv("POSTGRES_DB")
postgres_user = os.getenv("POSTGRES_USER")
postgres_password = os.getenv("POSTGRES_PASSWORD")

if (
    not DATABASE_URL
    and cloud_sql_connection
    and postgres_db
    and postgres_user
    and postgres_password
):
    DATABASE_URL = (
        f"postgresql+psycopg2://{quote_plus(postgres_user)}:{quote_plus(postgres_password)}"
        f"@/{postgres_db}?host=/cloudsql/{cloud_sql_connection}"
    )

if not DATABASE_URL:
    if os.getenv("VERCEL"):
        raise RuntimeError(
            "DATABASE_URL must point to a persistent PostgreSQL database "
            "when running on Vercel."
        )
    database_folder = ROOT_DIR / "database"
    database_folder.mkdir(parents=True, exist_ok=True)

    database_file = database_folder / "business_intelligence.db"

    DATABASE_URL = f"sqlite:///{database_file.as_posix()}"

if os.getenv("K_SERVICE") and DATABASE_URL.startswith("sqlite"):
    raise RuntimeError(
        "Cloud Run requires a persistent PostgreSQL DATABASE_URL or "
        "CLOUD_SQL_CONNECTION_NAME, POSTGRES_DB, POSTGRES_USER, and "
        "POSTGRES_PASSWORD. SQLite storage is temporary and not shared "
        "between Cloud Run instances."
    )

connect_args = {}

if DATABASE_URL.startswith("sqlite"):
    connect_args = {"check_same_thread": False}

engine = create_engine(
    DATABASE_URL,
    connect_args=connect_args,
    pool_pre_ping=True,
)

SessionLocal = sessionmaker(
    autocommit=False,
    autoflush=False,
    bind=engine,
)

Base = declarative_base()


def get_db():
    db = SessionLocal()

    try:
        yield db
    finally:
        db.close()
