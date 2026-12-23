"""Argon2id password hashing, PyJWT HttpOnly cookies, refresh tokens, CSRF & invoice tokens."""

from __future__ import annotations

import base64
import hashlib
import hmac
import secrets
from datetime import datetime, timedelta, timezone

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError, VerifyMismatchError
from fastapi import Depends, HTTPException, Request, Response, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.config import Settings, get_settings
from app.database import get_db
from app.models import AdminRefreshToken, AdminUser

ACCESS_COOKIE_NAME = "mdl_access"
REFRESH_COOKIE_NAME = "mdl_refresh"
CSRF_COOKIE_NAME = "mdl_csrf"
CSRF_HEADER_NAME = "X-CSRF-Token"

MUTATING_METHODS = frozenset({"POST", "PUT", "PATCH", "DELETE"})
ADMIN_ROLES = frozenset({"admin"})

_argon2_hasher = PasswordHasher()
bearer_scheme = HTTPBearer(auto_error=False)


def is_admin_role(role: str | None) -> bool:
    """Return True only when the persisted user role grants studio administrator access."""
    return (role or "").strip().lower() in ADMIN_ROLES


# ── Password Hashing (Argon2id + legacy PBKDF2 upgrade path) ─────────────────


def hash_password(password: str) -> str:
    """Hash a password using Argon2id (OWASP recommended)."""
    return _argon2_hasher.hash(password)


def _verify_legacy_pbkdf2(password: str, stored_hash: str) -> bool:
    try:
        scheme, salt_val, expected_b64 = stored_hash.split("$", 2)
        if scheme != "pbkdf2_sha256":
            return False
        dk = hashlib.pbkdf2_hmac(
            "sha256", password.encode("utf-8"), salt_val.encode("utf-8"), 120_000
        )
        candidate_b64 = base64.b64encode(dk).decode("ascii")
        return hmac.compare_digest(candidate_b64, expected_b64)
    except ValueError:
        return False


def verify_password(password: str, stored_hash: str) -> bool:
    """Verify password against Argon2id hash (or legacy PBKDF2 hash)."""
    if stored_hash.startswith("pbkdf2_sha256$"):
        return _verify_legacy_pbkdf2(password, stored_hash)
    try:
        return _argon2_hasher.verify(stored_hash, password)
    except (VerifyMismatchError, VerificationError, InvalidHashError):
        return False


def password_needs_rehash(stored_hash: str) -> bool:
    """Return True if a stored password uses legacy PBKDF2 or outdated Argon2 parameters."""
    if stored_hash.startswith("pbkdf2_sha256$"):
        return True
    try:
        return _argon2_hasher.check_needs_rehash(stored_hash)
    except InvalidHashError:
        return True


# ── PyJWT Short-Lived Access Tokens ──────────────────────────────────────────


def create_access_token(admin: AdminUser, settings: Settings | None = None) -> str:
    cfg = settings or get_settings()
    now = datetime.now(timezone.utc)
    exp = now + timedelta(minutes=cfg.access_token_ttl_minutes)
    payload = {
        "sub": str(admin.id),
        "email": admin.email,
        "role": admin.role,
        "type": "access",
        "iat": int(now.timestamp()),
        "exp": int(exp.timestamp()),
    }
    return jwt.encode(payload, cfg.jwt_secret, algorithm="HS256")


def decode_access_token(token: str, settings: Settings | None = None) -> dict[str, object]:
    cfg = settings or get_settings()
    try:
        payload = jwt.decode(
            token,
            cfg.jwt_secret,
            algorithms=["HS256"],
            options={"require": ["exp", "sub", "iat", "type"]},
        )
        if payload.get("type") != "access":
            raise ValueError("Invalid token type")
        return payload
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired admin session token.",
        ) from exc


# ── Server-Side Revocable Refresh Tokens ─────────────────────────────────────


def _hash_opaque_token(raw_token: str) -> str:
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def issue_refresh_token(
    db: Session, admin: AdminUser, settings: Settings | None = None
) -> str:
    cfg = settings or get_settings()
    raw_token = secrets.token_urlsafe(48)
    now = datetime.now(timezone.utc)
    record = AdminRefreshToken(
        admin_id=admin.id,
        token_hash=_hash_opaque_token(raw_token),
        expires_at=now + timedelta(days=cfg.refresh_token_ttl_days),
    )
    db.add(record)
    db.commit()
    return raw_token


def _ensure_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt


def rotate_refresh_token(
    db: Session, raw_token: str, settings: Settings | None = None
) -> tuple[AdminUser, str]:
    """Validate an opaque refresh token, revoke it, and issue a rotated replacement."""
    token_hash = _hash_opaque_token(raw_token)
    record = (
        db.query(AdminRefreshToken)
        .filter(AdminRefreshToken.token_hash == token_hash)
        .first()
    )
    now = datetime.now(timezone.utc)
    if (
        record is None
        or record.revoked_at is not None
        or _ensure_utc(record.expires_at) <= now
    ):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired refresh token.",
        )

    admin = db.query(AdminUser).filter(AdminUser.id == record.admin_id).first()
    if admin is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Admin account not found.",
        )

    record.revoked_at = now
    db.flush()
    new_raw = issue_refresh_token(db, admin, settings=settings)
    return admin, new_raw


def revoke_refresh_token(db: Session, raw_token: str | None) -> None:
    if not raw_token:
        return
    token_hash = _hash_opaque_token(raw_token)
    record = (
        db.query(AdminRefreshToken)
        .filter(
            AdminRefreshToken.token_hash == token_hash,
            AdminRefreshToken.revoked_at.is_(None),
        )
        .first()
    )
    if record is not None:
        record.revoked_at = datetime.now(timezone.utc)
        db.commit()


# ── HttpOnly Auth & CSRF Cookie Helpers ──────────────────────────────────────


def generate_csrf_token() -> str:
    return secrets.token_urlsafe(32)


def set_auth_cookies(
    response: Response,
    access_token: str,
    refresh_token: str,
    csrf_token: str,
    settings: Settings | None = None,
) -> None:
    cfg = settings or get_settings()
    secure = cfg.cookie_secure
    samesite = cfg.cookie_samesite

    response.set_cookie(
        key=ACCESS_COOKIE_NAME,
        value=access_token,
        max_age=cfg.access_token_ttl_minutes * 60,
        httponly=True,
        secure=secure,
        samesite=samesite,
        path="/",
    )
    response.set_cookie(
        key=REFRESH_COOKIE_NAME,
        value=refresh_token,
        max_age=cfg.refresh_token_ttl_days * 86400,
        httponly=True,
        secure=secure,
        samesite=samesite,
        path="/api/v1/auth",
    )
    response.set_cookie(
        key=CSRF_COOKIE_NAME,
        value=csrf_token,
        max_age=cfg.refresh_token_ttl_days * 86400,
        httponly=True,
        secure=secure,
        samesite=samesite,
        path="/",
    )


def clear_auth_cookies(response: Response, settings: Settings | None = None) -> None:
    cfg = settings or get_settings()
    secure = cfg.cookie_secure
    samesite = cfg.cookie_samesite

    response.delete_cookie(key=ACCESS_COOKIE_NAME, path="/", secure=secure, samesite=samesite)
    response.delete_cookie(
        key=REFRESH_COOKIE_NAME, path="/api/v1/auth", secure=secure, samesite=samesite
    )
    response.delete_cookie(key=CSRF_COOKIE_NAME, path="/", secure=secure, samesite=samesite)


def verify_csrf_protection(request: Request, settings: Settings | None = None) -> None:
    """Enforce Origin allowlist + X-CSRF-Token double-submit match for cookie-authenticated mutations."""
    if request.method.upper() not in MUTATING_METHODS:
        return

    cfg = settings or get_settings()
    origin = request.headers.get("origin")
    if origin and origin.rstrip("/") not in cfg.cors_origins:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Request origin is not permitted.",
        )

    cookie_csrf = request.cookies.get(CSRF_COOKIE_NAME, "")
    header_csrf = request.headers.get(CSRF_HEADER_NAME, "")
    if not cookie_csrf or not header_csrf or not hmac.compare_digest(cookie_csrf, header_csrf):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Missing or invalid CSRF token.",
        )


# ── FastAPI Auth & RBAC Dependencies ─────────────────────────────────────────


def _resolve_user_from_token(token: str, db: Session, settings: Settings) -> AdminUser:
    payload = decode_access_token(token, settings=settings)
    user_id = int(str(payload.get("sub", "0")))
    user = db.query(AdminUser).filter(AdminUser.id == user_id).first()
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Account not found.",
        )
    return user


def get_current_user(
    request: Request,
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> AdminUser:
    """Authenticate any signed-in user (customer, staff, or admin) via HttpOnly cookie or Bearer."""
    settings = get_settings()
    cookie_token = request.cookies.get(ACCESS_COOKIE_NAME)

    if cookie_token:
        verify_csrf_protection(request, settings=settings)
        return _resolve_user_from_token(cookie_token, db=db, settings=settings)

    if credentials and credentials.credentials:
        return _resolve_user_from_token(credentials.credentials, db=db, settings=settings)

    raise HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Authentication required.",
    )


def get_current_admin(
    current_user: AdminUser = Depends(get_current_user),
) -> AdminUser:
    """Enforce administrator RBAC strictly against the persisted database role."""
    if not is_admin_role(current_user.role):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Administrator privileges required.",
        )
    return current_user


require_admin = get_current_admin


def get_optional_admin(
    request: Request,
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> AdminUser | None:
    """Return authenticated AdminUser only if valid credentials belong to an admin role."""
    settings = get_settings()
    token = request.cookies.get(ACCESS_COOKIE_NAME) or (
        credentials.credentials if credentials and credentials.credentials else None
    )
    if not token:
        return None
    try:
        user = _resolve_user_from_token(token, db=db, settings=settings)
    except HTTPException:
        return None
    return user if is_admin_role(user.role) else None


# ── Stateless 192-bit Invoice Access Token (Protects Guest Invoice PII) ──────


def compute_invoice_access_token(
    invoice_number: str,
    customer_email: str,
    settings: Settings | None = None,
) -> str:
    """Derive an unforgeable HMAC-SHA256 access token for public guest invoice retrieval."""
    cfg = settings or get_settings()
    message = f"invoice:{invoice_number}:{customer_email.strip().lower()}".encode("utf-8")
    digest = hmac.new(cfg.jwt_secret.encode("utf-8"), message, hashlib.sha256).digest()
    return base64.urlsafe_b64encode(digest[:24]).rstrip(b"=").decode("ascii")


def verify_invoice_access_token(
    invoice_number: str,
    customer_email: str,
    provided_token: str | None,
    settings: Settings | None = None,
) -> bool:
    if not provided_token:
        return False
    expected = compute_invoice_access_token(
        invoice_number=invoice_number,
        customer_email=customer_email,
        settings=settings,
    )
    return hmac.compare_digest(expected, provided_token.strip())
