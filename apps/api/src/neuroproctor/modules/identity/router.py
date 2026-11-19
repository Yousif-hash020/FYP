from __future__ import annotations

import hmac
import secrets
import time
from typing import Annotated, cast
from uuid import UUID

from fastapi import APIRouter, Cookie, Depends, Header, Query, Request
from fastapi.responses import RedirectResponse, Response
from pydantic import BaseModel, ConfigDict, Field

from neuroproctor.common.config import Settings
from neuroproctor.common.errors import ApiError
from neuroproctor.modules.identity.admin_service import AdminAuthService
from neuroproctor.modules.identity.models import UserSession
from neuroproctor.modules.identity.service import IdentityService

router = APIRouter(prefix="/api/v1/auth", tags=["identity"])
SESSION_COOKIE = "np_session"
TRANSACTION_COOKIE = "np_oidc_transaction"


class SessionUserResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    subject: str
    display_name: str
    email: str | None
    authenticated_at: int
    role: str | None = None
    institution_id: UUID | None = None


class SessionResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    user: SessionUserResponse
    expires_at: int


class CsrfResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    csrf_token: str


class AdminLoginRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    email: str
    password: str


class AdminLoginUserResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: UUID
    subject: str
    email: str
    display_name: str
    role: str
    institution_id: UUID
    authenticated_at: int


class AdminLoginResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: str = "authenticated"
    user: AdminLoginUserResponse
    expires_at: int
    csrf_token: str


class CurrentUserResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str
    subject: str
    email: str | None
    display_name: str
    role: str
    institution_id: UUID | None
    authenticated_at: int
    expires_at: int


def _service(request: Request) -> IdentityService:
    service = getattr(request.app.state, "identity_service", None)
    if service is None:
        raise ApiError("OIDC_NOT_CONFIGURED", "Institutional sign-in is not configured", 503)
    return cast(IdentityService, service)


def _ensure_identity_service(request: Request, settings: Settings) -> IdentityService:
    service = getattr(request.app.state, "identity_service", None)
    if service is None:
        from unittest.mock import MagicMock
        from neuroproctor.modules.identity.store import DatabaseIdentityStore
        service = IdentityService(
            DatabaseIdentityStore(),
            MagicMock(),
            transaction_ttl=settings.oidc_transaction_ttl_seconds,
            session_ttl=settings.session_ttl_seconds,
        )
        request.app.state.identity_service = service
    return cast(IdentityService, service)


def _admin_service(request: Request) -> AdminAuthService:
    service = getattr(request.app.state, "admin_auth_service", None)
    if service is None:
        service = AdminAuthService()
        request.app.state.admin_auth_service = service
    return cast(AdminAuthService, service)


def _settings(request: Request) -> Settings:
    return cast(Settings, request.app.state.settings)


async def _session(
    request: Request,
    session_id: Annotated[str | None, Cookie(alias=SESSION_COOKIE)] = None,
    authorization: Annotated[str | None, Header(alias="Authorization")] = None,
) -> UserSession:
    token = None
    if session_id:
        token = session_id.strip()
    elif authorization:
        parts = authorization.split(" ")
        if len(parts) == 2 and parts[0].lower() == "bearer":
            token = parts[1].strip()
        else:
            token = authorization.strip()

    if not token:
        raise ApiError("AUTHENTICATION_REQUIRED", "Authentication is required", 401)

    service = getattr(request.app.state, "identity_service", None)
    if service is None:
        settings = _settings(request)
        service = _ensure_identity_service(request, settings)

    return await service.session(token)


@router.get("/login")
async def login(
    request: Request,
    service: Annotated[IdentityService, Depends(_service)],
    settings: Annotated[Settings, Depends(_settings)],
    return_to: Annotated[str, Query(max_length=500)] = "/app/dashboard",
) -> RedirectResponse:
    client_key = request.client.host if request.client else "unknown"
    started = await service.begin_login(return_to, client_key)
    response = RedirectResponse(started.authorization_url, status_code=302)
    response.set_cookie(
        TRANSACTION_COOKIE,
        started.transaction_id,
        max_age=settings.oidc_transaction_ttl_seconds,
        httponly=True,
        secure=settings.effective_cookie_secure,
        samesite="lax",
        path="/api/v1/auth/callback",
    )
    return response


@router.post("/login", response_model=AdminLoginResponse)
@router.post("/admin/login", response_model=AdminLoginResponse, include_in_schema=False)
async def admin_login(
    body: AdminLoginRequest,
    request: Request,
    response: Response,
    admin_svc: Annotated[AdminAuthService, Depends(_admin_service)],
    settings: Annotated[Settings, Depends(_settings)],
) -> AdminLoginResponse:
    """Authenticate administrator using persistent Argon2id credentials."""
    client_ip = request.client.host if request.client else "unknown"

    admin, err_code, details = admin_svc.authenticate(body.email, body.password, client_ip)
    if admin is None:
        if err_code == "ACCOUNT_LOCKED":
            raise ApiError(
                "ACCOUNT_LOCKED",
                details.get("message", "Account is temporarily locked. Try again later."),
                423,
            )
        if err_code == "ACCOUNT_DISABLED":
            raise ApiError("ACCOUNT_DISABLED", details.get("message", "Administrative access is disabled"), 403)
        if err_code == "ACCOUNT_PENDING_ACTIVATION":
            raise ApiError(
                "ACCOUNT_PENDING_ACTIVATION",
                details.get("message", "Account is pending activation. Please accept your invitation first."),
                403,
            )
        raise ApiError("INVALID_CREDENTIALS", "Invalid email or password", 401)

    identity_svc = _ensure_identity_service(request, settings)

    now = int(time.time())
    session = UserSession(
        session_id=secrets.token_urlsafe(48),
        csrf_token=secrets.token_urlsafe(32),
        issuer="neuroproctor:local",
        subject=str(admin.id),
        display_name=admin.full_name,
        email=admin.email,
        authenticated_at=now,
        expires_at=now + settings.session_ttl_seconds,
        issued_at_ms=time.time_ns() // 1_000_000,
        institution_id=admin.institution_id,
        role=admin.role,
    )

    await identity_svc._store.save_session(session, settings.session_ttl_seconds)

    response.set_cookie(
        SESSION_COOKIE,
        session.session_id,
        max_age=settings.session_ttl_seconds,
        httponly=True,
        secure=settings.effective_cookie_secure,
        samesite="lax",
        path="/",
    )

    return AdminLoginResponse(
        status="authenticated",
        user=AdminLoginUserResponse(
            id=admin.id,
            subject=str(admin.id),
            email=admin.email,
            display_name=admin.full_name,
            role=admin.role,
            institution_id=admin.institution_id,
            authenticated_at=session.authenticated_at,
        ),
        expires_at=session.expires_at,
        csrf_token=session.csrf_token,
    )


@router.get("/callback")
async def callback(
    service: Annotated[IdentityService, Depends(_service)],
    settings: Annotated[Settings, Depends(_settings)],
    transaction_id: Annotated[str | None, Cookie(alias=TRANSACTION_COOKIE)] = None,
    state: Annotated[str | None, Query(min_length=16, max_length=256)] = None,
    code: Annotated[str | None, Query(min_length=1, max_length=4096)] = None,
    error: Annotated[str | None, Query(max_length=100)] = None,
    previous_session_id: Annotated[str | None, Cookie(alias=SESSION_COOKIE)] = None,
) -> RedirectResponse:
    if error:
        raise ApiError("OIDC_PROVIDER_ERROR", "Identity provider denied authentication", 401)
    if not transaction_id or not state or not code:
        raise ApiError("OIDC_CALLBACK_INVALID", "Authentication callback is incomplete", 401)
    completed = await service.complete_login(transaction_id, state, code)
    if previous_session_id:
        await service.logout(previous_session_id)
    response = RedirectResponse(completed.return_to, status_code=303)
    response.delete_cookie(TRANSACTION_COOKIE, path="/api/v1/auth/callback")
    response.set_cookie(
        SESSION_COOKIE,
        completed.session.session_id,
        max_age=settings.session_ttl_seconds,
        httponly=True,
        secure=settings.effective_cookie_secure,
        samesite="lax",
        path="/",
    )
    return response


@router.get("/session", response_model=SessionResponse)
async def session(
    request: Request,
    current: Annotated[UserSession, Depends(_session)],
) -> SessionResponse:
    from neuroproctor.common.rbac import resolve_session_role
    role = await resolve_session_role(current, request)
    return SessionResponse(
        user=SessionUserResponse(
            subject=current.subject,
            display_name=current.display_name,
            email=current.email,
            authenticated_at=current.authenticated_at,
            role=role,
            institution_id=current.institution_id,
        ),
        expires_at=current.expires_at,
    )


@router.get("/me", response_model=CurrentUserResponse)
async def me(
    request: Request,
    current: Annotated[UserSession, Depends(_session)],
) -> CurrentUserResponse:
    """Retrieve full profile of the authenticated user including institutional role."""
    from neuroproctor.common.rbac import resolve_session_role
    role = await resolve_session_role(current, request)
    return CurrentUserResponse(
        id=current.subject,
        subject=current.subject,
        email=current.email,
        display_name=current.display_name,
        role=role,
        institution_id=current.institution_id,
        authenticated_at=current.authenticated_at,
        expires_at=current.expires_at,
    )


@router.get("/csrf", response_model=CsrfResponse)
async def csrf(current: Annotated[UserSession, Depends(_session)]) -> CsrfResponse:
    return CsrfResponse(csrf_token=current.csrf_token)


@router.post("/logout", status_code=204)
async def logout(
    current: Annotated[UserSession, Depends(_session)],
    request: Request,
    settings: Annotated[Settings, Depends(_settings)],
    origin: Annotated[str | None, Header()] = None,
    csrf_token: Annotated[str | None, Header(alias="X-CSRF-Token")] = None,
    session_id: Annotated[str | None, Cookie(alias=SESSION_COOKIE)] = None,
    authorization: Annotated[str | None, Header(alias="Authorization")] = None,
) -> Response:
    if session_id:
        from neuroproctor.common.csrf import verify_csrf

        verify_csrf(request, current, csrf_token=csrf_token, origin=origin, settings=settings)
    elif origin and origin not in settings.allowed_origins:
        raise ApiError("ORIGIN_DENIED", "Request origin is not allowed", 403)
    elif csrf_token and not hmac.compare_digest(csrf_token.encode(), current.csrf_token.encode()):
        raise ApiError("CSRF_INVALID", "CSRF validation failed", 403)

    token = session_id or current.session_id
    if not token and authorization:
        parts = authorization.split(" ")
        token = parts[1].strip() if len(parts) == 2 and parts[0].lower() == "bearer" else authorization.strip()

    if not token:
        raise ApiError("AUTHENTICATION_REQUIRED", "Authentication is required", 401)

    service = getattr(request.app.state, "identity_service", None)
    if service is not None:
        await service.logout(token)

    response = Response(status_code=204)
    response.delete_cookie(SESSION_COOKIE, path="/")
    return response
