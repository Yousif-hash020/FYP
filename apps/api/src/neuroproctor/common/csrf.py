"""Centralized CSRF protection for cookie-authenticated state modifications.

Enforces:
1. Safe HTTP methods (GET, HEAD, OPTIONS) do not require CSRF tokens.
2. State-changing HTTP methods (POST, PUT, PATCH, DELETE) with cookie authentication
   require valid X-CSRF-Token header.
3. Constant-time comparison using hmac.compare_digest to prevent timing attacks.
4. Origin header validation against configured allowed origins.
5. Standardized error envelopes (ORIGIN_DENIED, CSRF_REQUIRED, CSRF_INVALID).
"""

from __future__ import annotations

import hmac
import logging
from typing import Annotated

from fastapi import Cookie, Depends, Header, Request

from neuroproctor.common.config import Settings, get_settings
from neuroproctor.common.errors import ApiError
from neuroproctor.modules.identity.models import UserSession
from neuroproctor.modules.identity.router import SESSION_COOKIE

logger = logging.getLogger("neuroproctor.csrf")

SAFE_METHODS = frozenset({"GET", "HEAD", "OPTIONS"})


def verify_csrf(
    request: Request,
    session: UserSession,
    csrf_token: str | None = None,
    origin: str | None = None,
    settings: Settings | None = None,
) -> None:
    """Validate CSRF token and origin for state-modifying requests."""
    if request.method.upper() in SAFE_METHODS:
        return

    cfg = settings or getattr(request.app.state, "settings", None) or get_settings()

    # 1. Origin header verification
    req_origin = origin or request.headers.get("origin")
    if req_origin:
        allowed = set(cfg.allowed_origins)
        for o in list(allowed):
            if "localhost" in o:
                allowed.add(o.replace("localhost", "127.0.0.1"))
            if "127.0.0.1" in o:
                allowed.add(o.replace("127.0.0.1", "localhost"))
        if req_origin not in allowed:
            client_ip = request.client.host if request.client else "unknown"
            logger.warning(
                "AUDIT ALERT [ORIGIN_DENIED]: Rejected request to %s with disallowed origin '%s' from IP %s",
                request.url.path,
                req_origin,
                client_ip,
            )
            raise ApiError("ORIGIN_DENIED", "Request origin is not allowed", 403)

    # 2. X-CSRF-Token verification
    token = csrf_token or request.headers.get("x-csrf-token")
    if not token or not token.strip():
        logger.warning(
            "AUDIT ALERT [CSRF_REQUIRED]: Missing X-CSRF-Token header on %s %s",
            request.method,
            request.url.path,
        )
        raise ApiError(
            "CSRF_REQUIRED",
            "CSRF token is required for cookie-authenticated state modifications.",
            403,
        )

    expected = (session.csrf_token or "").strip()
    provided = token.strip()
    if not expected or not hmac.compare_digest(provided.encode("utf-8"), expected.encode("utf-8")):
        logger.warning(
            "AUDIT ALERT [CSRF_INVALID]: CSRF token mismatch on %s %s for user %s",
            request.method,
            request.url.path,
            session.subject,
        )
        raise ApiError("CSRF_INVALID", "CSRF validation failed", 403)
