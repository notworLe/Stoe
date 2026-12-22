"""SQLAlchemy database engine and session management (PostgreSQL primary)."""

from __future__ import annotations

from collections.abc import Generator
from typing import Any

from sqlalchemy import create_engine
from sqlalchemy.engine import Engine, make_url
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.config import get_settings, normalize_database_url


class Base(DeclarativeBase):
    """Base ORM declarative model."""


def build_engine_connect_args(database_url: str) -> dict[str, Any]:
    """Build driver-specific connect_args with Supabase Supavisor compatibility."""
    url = normalize_database_url(database_url)
    if url.startswith("sqlite"):
        return {"check_same_thread": False}

    parsed = make_url(url)
    host = (parsed.host or "").lower()
    connect_args: dict[str, Any] = {"connect_timeout": 10}

    # Supavisor (especially Transaction Pooler on port 6543) does not support
    # psycopg v3 server-side prepared statements reliably across pooled backends.
    if host.endswith(".pooler.supabase.com") or parsed.port == 6543:
        connect_args["prepare_threshold"] = None

    # Enforce SSL for Supabase hosts if sslmode was omitted from DATABASE_URL.
    if (
        (host.endswith(".supabase.co") or host.endswith(".supabase.com"))
        and "sslmode" not in parsed.query
    ):
        connect_args["sslmode"] = "require"

    return connect_args


def diagnose_db_operational_error(exc: Exception, database_url: str) -> str | None:
    """Return an actionable diagnostic hint (without leaking credentials) for common DB errors."""
    msg = str(exc).lower()
    if "enotfound" in msg or "tenant/user" in msg or "tenant or user not found" in msg:
        try:
            parsed = make_url(normalize_database_url(database_url))
            host = parsed.host or "<unknown-host>"
            user = parsed.username or "<unknown-user>"
        except Exception:
            host = "<unknown-host>"
            user = "<unknown-user>"
        return (
            f"Supabase pooler rejected tenant/user '{user}' on host '{host}' (ENOTFOUND). "
            "Common causes: (1) The Supabase Free Tier project is PAUSED after 7 days of inactivity — "
            "open Supabase Dashboard and click 'Restore project'; (2) The project was deleted or the "
            "project-ref in DATABASE_URL is outdated; (3) The pooler cluster prefix (e.g. aws-0 vs aws-1) "
            "or region does not match — copy the exact URI from Supabase Dashboard -> Connect -> "
            "Session pooler (port 5432) or Transaction pooler (port 6543) and update DATABASE_URL."
        )
    return None


def create_db_engine(database_url: str | None = None) -> Engine:
    url = normalize_database_url(database_url or get_settings().database_url)
    connect_args = build_engine_connect_args(url)
    if url.startswith("sqlite"):
        return create_engine(
            url,
            pool_pre_ping=True,
            connect_args=connect_args,
        )
    return create_engine(
        url,
        pool_pre_ping=True,
        pool_recycle=300,
        pool_size=5,
        max_overflow=5,
        connect_args=connect_args,
    )


engine = create_db_engine()
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def configure_database(database_url: str) -> None:
    """Re-bind the global engine and session factory (used in tests)."""
    global engine, SessionLocal
    engine = create_db_engine(database_url)
    SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
