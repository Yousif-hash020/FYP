from __future__ import annotations

import hmac
from typing import Annotated, cast

from fastapi import APIRouter, Cookie, Depends, Header, Query, Request
from fastapi.responses import RedirectResponse, Response
from pydantic import BaseModel, ConfigDict

from neuroproctor.common.config import Settings
from neuroproctor.common.errors import ApiError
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


class SessionResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    user: SessionUserResponse
    expires_at: int


class CsrfResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    csrf_token: str


def _service(request: Request) -> IdentityService:
    service = request.app.state.identity_service
    if service is None:
        raise ApiError("OIDC_NOT_CONFIGURED", "Institutional sign-in is not configured", 503)
    return cast(IdentityService, service)


def _settings(request: Request) -> Settings:
    return cast(Settings, request.app.state.settings)


async def _session(
    service: Annotated[IdentityService, Depends(_service)],
    session_id: Annotated[str | None, Cookie(alias=SESSION_COOKIE)] = None,
) -> UserSession:
    return await service.session(session_id)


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
async def session(current: Annotated[UserSession, Depends(_session)]) -> SessionResponse:
    return SessionResponse(
        user=SessionUserResponse(
            subject=current.subject,
            display_name=current.display_name,
            email=current.email,
            authenticated_at=current.authenticated_at,
        ),
        expires_at=current.expires_at,
    )


@router.get("/csrf", response_model=CsrfResponse)
async def csrf(current: Annotated[UserSession, Depends(_session)]) -> CsrfResponse:
    return CsrfResponse(csrf_token=current.csrf_token)


@router.post("/logout", status_code=204)
async def logout(
    current: Annotated[UserSession, Depends(_session)],
    service: Annotated[IdentityService, Depends(_service)],
    settings: Annotated[Settings, Depends(_settings)],
    origin: Annotated[str | None, Header()] = None,
    csrf_token: Annotated[str | None, Header(alias="X-CSRF-Token")] = None,
    session_id: Annotated[str | None, Cookie(alias=SESSION_COOKIE)] = None,
) -> Response:
    if origin not in settings.allowed_origins:
        raise ApiError("ORIGIN_DENIED", "Request origin is not allowed", 403)
    if not csrf_token or not hmac.compare_digest(csrf_token.encode(), current.csrf_token.encode()):
        raise ApiError("CSRF_INVALID", "CSRF validation failed", 403)
    if not session_id:
        raise ApiError("AUTHENTICATION_REQUIRED", "Authentication is required", 401)
    await service.logout(session_id)
    response = Response(status_code=204)
    response.delete_cookie(SESSION_COOKIE, path="/")
    return response
