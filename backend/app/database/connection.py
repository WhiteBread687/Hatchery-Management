"""Connections shared by future ingestion and query functions."""

import psycopg

from app.config import get_database_settings


def get_connection() -> psycopg.Connection:
    """Use with get_connection() as connection to commit/rollback and close."""
    settings = get_database_settings()
    return psycopg.connect(
        host=settings.host,
        port=settings.port,
        dbname=settings.dbname,
        user=settings.user,
        password=settings.password,
        connect_timeout=5,
        options="-c timezone=UTC -c statement_timeout=10000",
        application_name="hatchery_backend",
    )
