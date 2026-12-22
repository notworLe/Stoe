"""FastAPI entry point for Maison de Lua Ao Dai Rental Platform."""

from __future__ import annotations

import logging
import time
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from sqlalchemy import text
from sqlalchemy.exc import OperationalError, SQLAlchemyError

from app import database
from app.config import get_settings
from app.routers import admin, auth, public
from app.seed import seed_database

logger = logging.getLogger("maison_de_lua.startup")

DB_STARTUP_MAX_ATTEMPTS = 3
DB_STARTUP_RETRY_DELAY_SECONDS = 2.0


def _initialize_database(database_url: str) -> None:
    """Create tables and run idempotent seed with transient retry and clear diagnostics."""
    for attempt in range(1, DB_STARTUP_MAX_ATTEMPTS + 1):
        try:
            database.Base.metadata.create_all(bind=database.engine)
            db = database.SessionLocal()
            try:
                seed_database(db)
            finally:
                db.close()
            return
        except OperationalError as exc:
            hint = database.diagnose_db_operational_error(exc, database_url)
            if hint:
                logger.error("Database connection error: %s", hint)
                raise
            if attempt == DB_STARTUP_MAX_ATTEMPTS:
                logger.error(
                    "Database initialization failed after %d attempts: %s",
                    attempt,
                    exc,
                )
                raise
            logger.warning(
                "Transient database connection error on attempt %d/%d; retrying in %.1fs...",
                attempt,
                DB_STARTUP_MAX_ATTEMPTS,
                DB_STARTUP_RETRY_DELAY_SECONDS,
            )
            time.sleep(DB_STARTUP_RETRY_DELAY_SECONDS)


@asynccontextmanager
async def lifespan(_: FastAPI):
    settings = get_settings()
    settings.upload_dir.mkdir(parents=True, exist_ok=True)
    _initialize_database(settings.database_url)
    yield


def create_app() -> FastAPI:
    settings = get_settings()
    settings.upload_dir.mkdir(parents=True, exist_ok=True)

    application = FastAPI(
        title="Maison de Lua API",
        description="Editorial Vietnamese Ao Dai Rental Backend — Melbourne, Australia (AUD)",
        version="1.0.0",
        lifespan=lifespan,
    )

    application.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    application.mount(
        "/uploads",
        StaticFiles(directory=str(settings.upload_dir)),
        name="uploads",
    )

    application.include_router(public.router)
    application.include_router(auth.router)
    application.include_router(admin.router)

    @application.get("/", tags=["Health"])
    async def root() -> dict[str, str]:
        return {
            "service": "Maison de Lua API",
            "status": "ok",
            "currency": "AUD",
        }

    @application.get("/health", tags=["Health"])
    def health() -> dict[str, str]:
        try:
            with database.engine.connect() as conn:
                conn.execute(text("SELECT 1"))
        except SQLAlchemyError as exc:
            logger.warning("Health check database ping failed: %s", exc)
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Database connection failed.",
            ) from exc
        return {"status": "healthy", "database": "connected"}

    return application


app = create_app()
