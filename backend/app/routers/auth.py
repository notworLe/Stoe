"""Unified authentication endpoints with HttpOnly cookies, Argon2id, refresh rotation, RBAC & rate limiting."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database import get_db
from app.models import AdminUser
from app.rate_limit import rate_limit_dependency, rate_limiter
from app.schemas import AuthUserResponse, LoginRequest, LoginResponse, LogoutResponse
from app.security import (
    CSRF_COOKIE_NAME,
    REFRESH_COOKIE_NAME,
    clear_auth_cookies,
    create_access_token,
    generate_csrf_token,
    get_current_user,
    hash_password,
    is_admin_role,
    issue_refresh_token,
    password_needs_rehash,
    revoke_refresh_token,
    rotate_refresh_token,
    set_auth_cookies,
    verify_csrf_protection,
    verify_password,
)

router = APIRouter(prefix="/api/v1/auth", tags=["Auth"])

_login_ip_limiter = rate_limit_dependency(
    scope="auth_login_ip",
    limit_getter=lambda: get_settings().rate_limit_login_per_min,
    window_seconds=60,
)
_refresh_ip_limiter = rate_limit_dependency(
    scope="auth_refresh_ip",
    limit_getter=lambda: 20,
    window_seconds=60,
)


def _build_login_response(user: AdminUser, csrf_token: str) -> LoginResponse:
    user_out = AuthUserResponse.model_validate(user)
    user_out.csrf_token = csrf_token
    return LoginResponse(
        token_type="cookie",
        csrf_token=csrf_token,
        user=user_out,
        admin=user_out if is_admin_role(user.role) else None,
    )


@router.post(
    "/login",
    response_model=LoginResponse,
    dependencies=[Depends(_login_ip_limiter)],
)
def auth_login(
    payload: LoginRequest,
    response: Response,
    db: Session = Depends(get_db),
) -> LoginResponse:
    settings = get_settings()
    normalized_email = str(payload.email).strip().lower()
    if settings.rate_limit_enabled:
        rate_limiter.check(
            key=f"auth_login_email:{normalized_email}",
            limit=settings.rate_limit_login_per_min,
            window_seconds=60,
        )

    user = db.query(AdminUser).filter(AdminUser.email == normalized_email).first()
    if user is None or not verify_password(payload.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
        )

    # Transparently upgrade legacy PBKDF2 or outdated hashes to Argon2id on login
    if password_needs_rehash(user.password_hash):
        user.password_hash = hash_password(payload.password)
        db.commit()
        db.refresh(user)

    access_token = create_access_token(user, settings=settings)
    refresh_token = issue_refresh_token(db, user, settings=settings)
    csrf_token = generate_csrf_token()
    set_auth_cookies(
        response=response,
        access_token=access_token,
        refresh_token=refresh_token,
        csrf_token=csrf_token,
        settings=settings,
    )

    return _build_login_response(user, csrf_token)


@router.post(
    "/refresh",
    response_model=LoginResponse,
    dependencies=[Depends(_refresh_ip_limiter)],
)
def auth_refresh(
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
) -> LoginResponse:
    settings = get_settings()
    origin = request.headers.get("origin")
    if origin and origin.rstrip("/") not in settings.cors_origins:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Request origin is not permitted.",
        )

    raw_refresh = request.cookies.get(REFRESH_COOKIE_NAME)
    if not raw_refresh:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Refresh session missing.",
        )

    user, new_refresh = rotate_refresh_token(db, raw_refresh, settings=settings)
    new_access = create_access_token(user, settings=settings)
    new_csrf = generate_csrf_token()
    set_auth_cookies(
        response=response,
        access_token=new_access,
        refresh_token=new_refresh,
        csrf_token=new_csrf,
        settings=settings,
    )

    return _build_login_response(user, new_csrf)


@router.post("/logout", response_model=LogoutResponse)
def auth_logout(
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
) -> LogoutResponse:
    settings = get_settings()
    if request.cookies.get(CSRF_COOKIE_NAME):
        verify_csrf_protection(request, settings=settings)
    revoke_refresh_token(db, request.cookies.get(REFRESH_COOKIE_NAME))
    clear_auth_cookies(response, settings=settings)
    return LogoutResponse(message="Signed out successfully.")


@router.get("/me", response_model=AuthUserResponse)
def auth_me(
    request: Request,
    current_user: AdminUser = Depends(get_current_user),
) -> AuthUserResponse:
    user_out = AuthUserResponse.model_validate(current_user)
    user_out.csrf_token = request.cookies.get(CSRF_COOKIE_NAME)
    return user_out
