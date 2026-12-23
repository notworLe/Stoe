"""FastAPI entry point for Maison de Lua Ao Dai Rental Platform."""

from __future__ import annotations

import logging
import time
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import text
from sqlalchemy.exc import OperationalError, SQLAlchemyError

from app import database
from app.config import get_settings, validate_production_settings
from app.routers import admin, auth, public
from app.seed import seed_database

logger = logging.getLogger("maison_de_lua.startup")

DB_STARTUP_MAX_ATTEMPTS = 3
DB_STARTUP_RETRY_DELAY_SECONDS = 2.0

MAX_JSON_BODY_BYTES = 1 * 1024 * 1024  # 1 MB for standard JSON endpoints
MAX_UPLOAD_REQUEST_BYTES = 10 * 1024 * 1024  # 10 MB ceiling for multipart image uploads

ALLOWED_CORS_METHODS = ["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"]
ALLOWED_CORS_HEADERS = ["Authorization", "Content-Type", "X-CSRF-Token"]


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
    validate_production_settings(settings)
    settings.upload_dir.mkdir(parents=True, exist_ok=True)
    _initialize_database(settings.database_url)
    yield


def create_app() -> FastAPI:
    settings = get_settings()
    validate_production_settings(settings)
    settings.upload_dir.mkdir(parents=True, exist_ok=True)

    application = FastAPI(
        title="Maison de Lua API",
        description="Editorial Vietnamese Ao Dai Rental Backend — Melbourne, Australia (AUD)",
        version="1.0.0",
        lifespan=lifespan,
        docs_url=None if settings.is_production else "/docs",
        redoc_url=None if settings.is_production else "/redoc",
        openapi_url=None if settings.is_production else "/openapi.json",
    )

    @application.middleware("http")
    async def enforce_body_size_and_security_headers(request: Request, call_next):
        content_length_raw = request.headers.get("content-length")
        if content_length_raw:
            try:
                content_length = int(content_length_raw)
            except ValueError:
                return JSONResponse(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    content={"detail": "Invalid Content-Length header."},
                )
            limit = (
                MAX_UPLOAD_REQUEST_BYTES
                if request.url.path == "/api/v1/admin/upload"
                else MAX_JSON_BODY_BYTES
            )
            if content_length > limit:
                return JSONResponse(
                    status_code=status.HTTP_413_CONTENT_TOO_LARGE,
                    content={"detail": "Request payload exceeds allowed size limit."},
                )

        response = await call_next(request)
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        response.headers.setdefault(
            "Permissions-Policy", "camera=(), microphone=(), geolocation=()"
        )
        if settings.is_production or request.headers.get("x-forwarded-proto") == "https":
            response.headers.setdefault(
                "Strict-Transport-Security", "max-age=31536000; includeSubDomains"
            )
        return response

    application.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=ALLOWED_CORS_METHODS,
        allow_headers=ALLOWED_CORS_HEADERS,
    )

    @application.exception_handler(Exception)
    async def unhandled_exception_handler(_: Request, exc: Exception) -> JSONResponse:
        logger.exception("Unhandled application error: %s", type(exc).__name__)
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content={"detail": "Internal server error."},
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
            logger.warning("Health check database ping failed: %s", type(exc).__name__)
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Database connection failed.",
            ) from exc
        return {"status": "healthy", "database": "connected"}

    return application


app = create_app()
