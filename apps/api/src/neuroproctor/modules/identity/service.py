from __future__ import annotations

import base64
import hashlib
import hmac
import secrets
import time
from dataclasses import dataclass
from urllib.parse import unquote, urlsplit

from neuroproctor.common.errors import ApiError
from neuroproctor.modules.identity.models import OIDCChallenge, UserSession
from neuroproctor.modules.identity.oidc import OIDCProvider, OIDCValidationError
from neuroproctor.modules.identity.store import IdentityStore


@dataclass(frozen=True, slots=True)
class LoginStart:
    transaction_id: str
    authorization_url: str


@dataclass(frozen=True, slots=True)
class LoginComplete:
    session: UserSession
    return_to: str


class IdentityService:
    def __init__(
        self,
        store: IdentityStore,
        provider: OIDCProvider,
        *,
        transaction_ttl: int,
        session_ttl: int,
        login_rate_limit: int = 20,
        login_rate_window: int = 60,
    ) -> None:
        self._store = store
        self._provider = provider
        self._transaction_ttl = transaction_ttl
        self._session_ttl = session_ttl
        self._login_rate_limit = login_rate_limit
        self._login_rate_window = login_rate_window

    async def begin_login(self, return_to: str, client_key: str = "unknown") -> LoginStart:
        permitted = await self._store.consume_rate_limit(
            f"login:{client_key}", self._login_rate_limit, self._login_rate_window
        )
        if not permitted:
            raise ApiError("AUTH_RATE_LIMITED", "Too many authentication attempts", 429)
        transaction_id = secrets.token_urlsafe(32)
        state = secrets.token_urlsafe(32)
        nonce = secrets.token_urlsafe(32)
        verifier = secrets.token_urlsafe(64)
        challenge = (
            base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest())
            .decode()
            .rstrip("=")
        )
        safe_return = return_to if _is_safe_local_return(return_to) else "/"
        await self._store.save_challenge(
            transaction_id,
            OIDCChallenge(
                state=state,
                nonce=nonce,
                code_verifier=verifier,
                return_to=safe_return,
            ),
            self._transaction_ttl,
        )
        try:
            authorization_url = await self._provider.authorization_url(state, nonce, challenge)
        except (OIDCValidationError, OSError) as exc:
            await self._store.pop_challenge(transaction_id)
            raise ApiError(
                "OIDC_PROVIDER_UNAVAILABLE",
                "Identity provider is temporarily unavailable",
                503,
            ) from exc
        return LoginStart(transaction_id=transaction_id, authorization_url=authorization_url)

    async def complete_login(self, transaction_id: str, state: str, code: str) -> LoginComplete:
        challenge = await self._store.pop_challenge(transaction_id)
        if challenge is None or not hmac.compare_digest(challenge.state.encode(), state.encode()):
            raise ApiError(
                "OIDC_STATE_INVALID",
                "Authentication transaction is invalid or expired",
                401,
            )
        try:
            identity = await self._provider.exchange_code(
                code, challenge.code_verifier, challenge.nonce
            )
        except OIDCValidationError as exc:
            raise ApiError(
                "OIDC_TOKEN_INVALID",
                "Identity provider response was rejected",
                401,
            ) from exc
        if not await self._store.subject_is_active(identity.issuer, identity.subject):
            raise ApiError("IDENTITY_DEACTIVATED", "Institutional access is inactive", 401)
        now = int(time.time())
        session = UserSession(
            session_id=secrets.token_urlsafe(48),
            csrf_token=secrets.token_urlsafe(32),
            issuer=identity.issuer,
            subject=identity.subject,
            display_name=identity.display_name,
            email=identity.email,
            authenticated_at=identity.authenticated_at,
            expires_at=now + self._session_ttl,
        )
        await self._store.save_session(session, self._session_ttl)
        return LoginComplete(session=session, return_to=challenge.return_to)

    async def session(self, session_id: str | None) -> UserSession:
        if not session_id:
            raise ApiError("AUTHENTICATION_REQUIRED", "Authentication is required", 401)
        session = await self._store.get_session(session_id)
        if session is None or session.expires_at <= int(time.time()):
            if session is not None:
                await self._store.delete_session(session_id)
            raise ApiError("SESSION_EXPIRED", "Session is invalid or expired", 401)
        return session

    async def logout(self, session_id: str) -> None:
        await self._store.delete_session(session_id)

    async def revoke_identity(self, issuer: str, subject: str) -> None:
        """Invalidate every browser session after a trusted revocation signal."""
        await self._store.delete_subject_sessions(issuer, subject)

    async def deactivate_identity(self, issuer: str, subject: str) -> None:
        """Deny future logins and existing sessions after trusted deactivation."""
        await self._store.deactivate_subject(issuer, subject)


def _is_safe_local_return(value: str) -> bool:
    decoded = unquote(value)
    parsed = urlsplit(decoded)
    return (
        parsed.scheme == ""
        and parsed.netloc == ""
        and decoded.startswith("/")
        and not decoded.startswith("//")
        and "\\" not in decoded
        and not any(character.isspace() or ord(character) < 32 for character in decoded)
    )
