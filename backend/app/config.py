"""Application configuration loaded and validated via pydantic-settings."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Literal

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parent.parent
REPO_ROOT = BASE_DIR.parent

WEAK_JWT_SECRETS = frozenset(
    {
        "",
        "change-this-secret-in-production",
        "change_this_random_secret_min_32_chars",
        "maison-de-lua-dev-secret-change-in-production",
        "secret",
        "changeme",
    }
)

WEAK_ADMIN_PASSWORDS = frozenset(
    {
        "",
        "admin123",
        "admin",
        "password",
        "123456",
        "12345678",
        "change_this_admin_password",
    }
)


def normalize_database_url(url: str) -> str:
    """Ensure PostgreSQL URLs from Supabase/Neon/Render use SQLAlchemy psycopg v3 driver."""
    cleaned = url.strip().strip('"').strip("'").strip()
    if cleaned.startswith("postgres://"):
        return "postgresql+psycopg://" + cleaned[len("postgres://") :]
    if cleaned.startswith("postgresql+psycopg2://"):
        return "postgresql+psycopg://" + cleaned[len("postgresql+psycopg2://") :]
    if cleaned.startswith("postgresql://"):
        return "postgresql+psycopg://" + cleaned[len("postgresql://") :]
    return cleaned


def _detect_app_env() -> Literal["development", "production", "test"]:
    raw = os.getenv("APP_ENV", "").strip().lower()
    if raw in ("development", "production", "test"):
        return raw  # type: ignore[return-value]
    if os.getenv("PYTEST_CURRENT_TEST"):
        return "test"
    if os.getenv("RENDER", "").strip().lower() in ("true", "1"):
        return "production"
    return "development"


class Settings(BaseSettings):
    """Typed environment settings with fail-fast production security validation."""

    model_config = SettingsConfigDict(
        env_file=(str(REPO_ROOT / ".env"), str(REPO_ROOT / ".env.local")),
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
        populate_by_name=True,
    )

    app_env: Literal["development", "production", "test"] = Field(
        default_factory=_detect_app_env
    )

    # Database configuration
    database_url_raw: str | None = Field(default=None, validation_alias="DATABASE_URL")
    postgres_user: str = Field(default="notworle", validation_alias="POSTGRES_USER")
    postgres_password: SecretStr = Field(
        default=SecretStr("123123123"), validation_alias="POSTGRES_PASSWORD"
    )
    postgres_host: str = Field(default="localhost", validation_alias="POSTGRES_HOST")
    postgres_port: str = Field(default="5432", validation_alias="POSTGRES_PORT")
    postgres_db: str = Field(default="stoe", validation_alias="POSTGRES_DB")

    # CORS
    cors_origins_raw: str = Field(
        default="http://localhost:3000,http://127.0.0.1:3000",
        validation_alias="CORS_ORIGINS",
    )

    # Admin & Auth
    admin_email: str = Field(
        default="admin@maisondelua.com.au", validation_alias="ADMIN_EMAIL"
    )
    admin_password_secret: SecretStr = Field(
        default=SecretStr("admin123"), validation_alias="ADMIN_PASSWORD"
    )
    jwt_secret_value: SecretStr = Field(
        default=SecretStr("maison-de-lua-dev-secret-change-in-production"),
        validation_alias="JWT_SECRET",
    )
    access_token_ttl_minutes: int = Field(
        default=15, ge=5, le=120, validation_alias="ACCESS_TOKEN_TTL_MINUTES"
    )
    refresh_token_ttl_days: int = Field(
        default=7, ge=1, le=30, validation_alias="REFRESH_TOKEN_TTL_DAYS"
    )

    # Cookie settings (auto-hardened in production)
    cookie_secure_override: bool | None = Field(
        default=None, validation_alias="COOKIE_SECURE"
    )
    cookie_samesite_override: Literal["lax", "strict", "none"] | None = Field(
        default=None, validation_alias="COOKIE_SAMESITE"
    )

    # Payment processing mode ("manual" never auto-marks unverified card requests as paid)
    payment_provider: Literal["manual", "stripe"] = Field(
        default="manual", validation_alias="PAYMENT_PROVIDER"
    )

    # SMTP Email
    smtp_host: str = Field(default="", validation_alias="SMTP_HOST")
    smtp_port: int = Field(default=587, validation_alias="SMTP_PORT")
    smtp_user: str = Field(default="", validation_alias="SMTP_USER")
    smtp_password_secret: SecretStr = Field(
        default=SecretStr(""), validation_alias="SMTP_PASSWORD"
    )
    smtp_from: str = Field(
        default="hello@maisondelua.com.au", validation_alias="SMTP_FROM"
    )

    # Storage
    upload_dir_raw: str = Field(
        default=str(BASE_DIR / "uploads"), validation_alias="UPLOAD_DIR"
    )
    supabase_url_raw: str = Field(default="", validation_alias="SUPABASE_URL")
    supabase_service_role_key_secret: SecretStr = Field(
        default=SecretStr(""), validation_alias="SUPABASE_SERVICE_ROLE_KEY"
    )
    supabase_storage_bucket_raw: str = Field(
        default="maison-de-lua-media", validation_alias="SUPABASE_STORAGE_BUCKET"
    )

    # Rate limits
    rate_limit_enabled: bool = Field(default=True, validation_alias="RATE_LIMIT_ENABLED")
    rate_limit_login_per_min: int = Field(
        default=5, ge=1, validation_alias="RATE_LIMIT_LOGIN_PER_MIN"
    )
    rate_limit_checkout_per_min: int = Field(
        default=10, ge=1, validation_alias="RATE_LIMIT_CHECKOUT_PER_MIN"
    )
    rate_limit_invoice_per_min: int = Field(
        default=15, ge=1, validation_alias="RATE_LIMIT_INVOICE_PER_MIN"
    )

    @property
    def is_production(self) -> bool:
        return self.app_env == "production"

    @property
    def database_url(self) -> str:
        if self.database_url_raw and self.database_url_raw.strip():
            return normalize_database_url(self.database_url_raw)
        pg_pass = self.postgres_password.get_secret_value()
        return (
            f"postgresql+psycopg://{self.postgres_user}:{pg_pass}"
            f"@{self.postgres_host}:{self.postgres_port}/{self.postgres_db}"
        )

    @property
    def cors_origins(self) -> list[str]:
        return [
            origin.strip().rstrip("/")
            for origin in self.cors_origins_raw.split(",")
            if origin.strip()
        ]

    @property
    def admin_password(self) -> str:
        return self.admin_password_secret.get_secret_value()

    @property
    def jwt_secret(self) -> str:
        return self.jwt_secret_value.get_secret_value()

    @property
    def smtp_password(self) -> str:
        return self.smtp_password_secret.get_secret_value()

    @property
    def upload_dir(self) -> Path:
        return Path(self.upload_dir_raw)

    @property
    def supabase_url(self) -> str:
        return self.supabase_url_raw.strip().rstrip("/")

    @property
    def supabase_service_role_key(self) -> str:
        return self.supabase_service_role_key_secret.get_secret_value().strip()

    @property
    def supabase_storage_bucket(self) -> str:
        return self.supabase_storage_bucket_raw.strip() or "maison-de-lua-media"

    @property
    def cookie_secure(self) -> bool:
        if self.cookie_secure_override is not None:
            return self.cookie_secure_override
        return self.is_production

    @property
    def cookie_samesite(self) -> Literal["lax", "strict", "none"]:
        if self.cookie_samesite_override is not None:
            return self.cookie_samesite_override
        # Production runs cross-site (Vercel frontend -> Render backend over HTTPS),
        # so Secure + SameSite=None is required alongside strict CSRF header validation.
        if self.cookie_secure:
            has_external_origin = any(
                origin.startswith("https://")
                and "localhost" not in origin
                and "127.0.0.1" not in origin
                for origin in self.cors_origins
            )
            if has_external_origin:
                return "none"
        return "lax"


def validate_production_settings(settings: Settings) -> None:
    """Fail fast in production if secrets, admin password, or CORS are insecure."""
    if not settings.is_production:
        return

    errors: list[str] = []
    jwt_secret = settings.jwt_secret.strip()
    if len(jwt_secret) < 32 or jwt_secret in WEAK_JWT_SECRETS:
        errors.append(
            "JWT_SECRET must be a strong random string of at least 32 characters in production."
        )

    admin_password = settings.admin_password.strip()
    if len(admin_password) < 12 or admin_password.lower() in WEAK_ADMIN_PASSWORDS:
        errors.append(
            "ADMIN_PASSWORD must be at least 12 characters and must not use a default password in production."
        )

    if not settings.cors_origins or any(origin == "*" for origin in settings.cors_origins):
        errors.append(
            "CORS_ORIGINS must specify explicit HTTPS origins (wildcard '*' is forbidden in production)."
        )

    if errors:
        raise RuntimeError(
            "Refusing to start in production due to insecure configuration:\n- "
            + "\n- ".join(errors)
        )


def get_settings() -> Settings:
    return Settings()
