from __future__ import annotations

import asyncio
import base64
import hashlib
import time

import pytest

from neuroproctor.common.errors import ApiError
from neuroproctor.modules.identity.models import VerifiedIdentity
from neuroproctor.modules.identity.oidc import OIDCValidationError
from neuroproctor.modules.identity.service import IdentityService
from neuroproctor.modules.identity.store import InMemoryIdentityStore


class FakeProvider:
    def __init__(self) -> None:
        self.state = ""
        self.nonce = ""
        self.challenge = ""
        self.exchange_error = False

    async def authorization_url(self, state: str, nonce: str, code_challenge: str) -> str:
        self.state = state
        self.nonce = nonce
        self.challenge = code_challenge
        return f"https://idp.example/authorize?state={state}"

    async def exchange_code(
        self, code: str, code_verifier: str, expected_nonce: str
    ) -> VerifiedIdentity:
        if self.exchange_error:
            raise OIDCValidationError("rejected")
        assert code == "authorization-code"
        assert expected_nonce == self.nonce
        derived = (
            base64.urlsafe_b64encode(hashlib.sha256(code_verifier.encode()).digest())
            .decode()
            .rstrip("=")
        )
        assert derived == self.challenge
        return VerifiedIdentity(
            issuer="https://idp.example",
            subject="subject-1",
            display_name="Synthetic Student",
            email="student@example.invalid",
            authenticated_at=int(time.time()),
        )


def service() -> tuple[IdentityService, FakeProvider]:
    provider = FakeProvider()
    return (
        IdentityService(InMemoryIdentityStore(), provider, transaction_ttl=300, session_ttl=3600),
        provider,
    )


def test_login_uses_pkce_and_issues_revocable_server_session() -> None:
    async def scenario() -> None:
        identity, provider = service()
        started = await identity.begin_login("/app/dashboard?tab=one")
        assert started.transaction_id
        assert provider.challenge

        completed = await identity.complete_login(
            started.transaction_id, provider.state, "authorization-code"
        )
        assert completed.return_to == "/app/dashboard?tab=one"
        assert completed.session.subject == "subject-1"
        assert await identity.session(completed.session.session_id) == completed.session

        await identity.revoke_identity("https://idp.example", "subject-1")
        with pytest.raises(ApiError, match="SESSION_EXPIRED"):
            await identity.session(completed.session.session_id)

        second = await identity.begin_login("/")
        second_session = await identity.complete_login(
            second.transaction_id, provider.state, "authorization-code"
        )
        await identity.logout(second_session.session.session_id)
        with pytest.raises(ApiError, match="SESSION_EXPIRED"):
            await identity.session(second_session.session.session_id)

    asyncio.run(scenario())


def test_state_is_one_time_and_token_failure_denies_session() -> None:
    async def scenario() -> None:
        identity, provider = service()
        started = await identity.begin_login("/app/dashboard")

        with pytest.raises(ApiError, match="OIDC_STATE_INVALID"):
            await identity.complete_login(
                started.transaction_id, "wrong-state", "authorization-code"
            )
        with pytest.raises(ApiError, match="OIDC_STATE_INVALID"):
            await identity.complete_login(
                started.transaction_id, provider.state, "authorization-code"
            )

        retry = await identity.begin_login("/app/dashboard")
        provider.exchange_error = True
        with pytest.raises(ApiError, match="OIDC_TOKEN_INVALID"):
            await identity.complete_login(
                retry.transaction_id, provider.state, "authorization-code"
            )

    asyncio.run(scenario())


@pytest.mark.parametrize(
    "unsafe",
    [
        "https://evil.example/steal",
        "//evil.example/steal",
        "/\\evil.example/steal",
        "/%2f%2fevil.example/steal",
        "/app/dashboard%0d%0aX-Evil:true",
    ],
)
def test_unsafe_return_target_falls_back_to_root(unsafe: str) -> None:
    async def scenario() -> None:
        identity, provider = service()
        started = await identity.begin_login(unsafe)
        completed = await identity.complete_login(
            started.transaction_id, provider.state, "authorization-code"
        )
        assert completed.return_to == "/"

    asyncio.run(scenario())


def test_expired_session_is_removed(monkeypatch: pytest.MonkeyPatch) -> None:
    async def scenario() -> None:
        identity, provider = service()
        started = await identity.begin_login("/")
        completed = await identity.complete_login(
            started.transaction_id, provider.state, "authorization-code"
        )
        monkeypatch.setattr(
            "neuroproctor.modules.identity.service.time.time",
            lambda: completed.session.expires_at + 1,
        )
        with pytest.raises(ApiError, match="SESSION_EXPIRED"):
            await identity.session(completed.session.session_id)

    asyncio.run(scenario())


def test_login_rate_limit_fails_closed() -> None:
    async def scenario() -> None:
        provider = FakeProvider()
        identity = IdentityService(
            InMemoryIdentityStore(),
            provider,
            transaction_ttl=300,
            session_ttl=3600,
            login_rate_limit=1,
            login_rate_window=60,
        )
        await identity.begin_login("/", "client-1")
        with pytest.raises(ApiError, match="AUTH_RATE_LIMITED") as error:
            await identity.begin_login("/", "client-1")
        assert error.value.status_code == 429
        await identity.begin_login("/", "client-2")

    asyncio.run(scenario())


def test_unicode_state_denies_instead_of_crashing() -> None:
    async def scenario() -> None:
        identity, _ = service()
        started = await identity.begin_login("/")
        with pytest.raises(ApiError, match="OIDC_STATE_INVALID"):
            await identity.complete_login(started.transaction_id, "متبادل", "code")

    asyncio.run(scenario())


def test_deactivation_denies_existing_session_and_future_login() -> None:
    async def scenario() -> None:
        identity, provider = service()
        started = await identity.begin_login("/")
        completed = await identity.complete_login(
            started.transaction_id, provider.state, "authorization-code"
        )
        await identity.deactivate_identity("https://idp.example", "subject-1")
        with pytest.raises(ApiError, match="SESSION_EXPIRED"):
            await identity.session(completed.session.session_id)
        again = await identity.begin_login("/")
        with pytest.raises(ApiError, match="IDENTITY_DEACTIVATED"):
            await identity.complete_login(
                again.transaction_id, provider.state, "authorization-code"
            )

    asyncio.run(scenario())


def test_transaction_expiry_denies_callback(monkeypatch: pytest.MonkeyPatch) -> None:
    async def scenario() -> None:
        identity, provider = service()
        started = await identity.begin_login("/")
        future = time.monotonic() + 301
        monkeypatch.setattr("neuroproctor.modules.identity.store.time.monotonic", lambda: future)
        with pytest.raises(ApiError, match="OIDC_STATE_INVALID"):
            await identity.complete_login(
                started.transaction_id, provider.state, "authorization-code"
            )

    asyncio.run(scenario())
