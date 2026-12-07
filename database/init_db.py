"""Database schema initialization helper."""

from __future__ import annotations

from database.connection import init_database


def main() -> None:
    """Create all database tables."""
    init_database()
    print("Database schema initialized successfully.")


if __name__ == "__main__":
    main()
