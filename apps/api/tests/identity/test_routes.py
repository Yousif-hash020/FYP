from __future__ import annotations

import time
from typing import Literal
from urllib.parse import parse_qs, urlparse

import pytest
from fastapi.testclient import TestClient
from pydantic import SecretStr

from neuroproctor.common.config import Settings
from neuroproctor.main import create_app
from neuroproctor.modules.identity.models import VerifiedIdentity
from neuroproctor.modules.identity.service import IdentityService
from neuroproctor.modules.identity.store import InMemoryIdentityStore


class RouteProvider:
    async def authorization_url(self, state: str, nonce: str, code_challenge: str) -> str:
        return (
            "https://idp.example/authorize?"
            f"state={state}&nonce={nonce}&code_challenge={code_challenge}"
        )

    async def exchange_code(
        self, code: str, code_verifier: str, expected_nonce: str
    ) -> VerifiedIdentity:
        del code_verifier, expected_nonce
        if code != "valid-code":
            raise AssertionError("unexpected test code")
        return VerifiedIdentity(
            issuer="https://idp.example",
            subject="subject-1",
            display_name="Synthetic Student",
            email="student@example.invalid",
            authenticated_at=int(time.time()),
        )


def route_client(*, secure: bool = False) -> TestClient:
    environment: Literal["production", "test"] = "production" if secure else "test"
    settings = Settings(
        _env_file=None,
        oidc_backchannel_base_url=None,
        environment=environment,
        allowed_origins=["https://app.example"] if secure else ["http://localhost:5173"],
        oidc_issuer="https://idp.example",
        oidc_client_secret=SecretStr("test-only-secret") if secure else None,
        oidc_redirect_uri=(
            "https://app.example/api/v1/auth/callback"
            if secure
            else "http://localhost:8000/api/v1/auth/callback"
        ),
    )
    service = IdentityService(
        InMemoryIdentityStore(), RouteProvider(), transaction_ttl=300, session_ttl=3600
    )
    return TestClient(
        create_app(settings, identity_service=service),
        base_url="https://app.example" if secure else "http://localhost:5173",
        raise_server_exceptions=False,
    )


def authenticate(client: TestClient) -> None:
    login = client.get("/api/v1/auth/login?return_to=/app/dashboard", follow_redirects=False)
    assert login.status_code == 302
    query = parse_qs(urlparse(login.headers["location"]).query)
    callback = client.get(
        "/api/v1/auth/callback",
        params={"state": query["state"][0], "code": "valid-code"},
        follow_redirects=False,
    )
    assert callback.status_code == 303
    assert callback.headers["location"] == "/app/dashboard"


def test_full_browser_session_and_logout_flow() -> None:
    client = route_client()
    authenticate(client)

    session = client.get("/api/v1/auth/session")
    assert session.status_code == 200
    user = session.json()["user"]
    assert user["subject"] == "subject-1"
    assert user["display_name"] == "Synthetic Student"
    assert user["email"] == "student@example.invalid"
    assert "authenticated_at" in user
    assert "session_id" not in session.text
    assert "csrf" not in session.text

    csrf = client.get("/api/v1/auth/csrf")
    assert csrf.status_code == 200
    logout = client.post(
        "/api/v1/auth/logout",
        headers={
            "Origin": "http://localhost:5173",
            "X-CSRF-Token": csrf.json()["csrf_token"],
        },
    )
    assert logout.status_code == 204
    assert logout.content == b""
    assert client.get("/api/v1/auth/session").status_code == 401


def test_callback_replay_and_missing_inputs_are_denied() -> None:
    client = route_client()
    login = client.get("/api/v1/auth/login", follow_redirects=False)
    query = parse_qs(urlparse(login.headers["location"]).query)
    transaction = client.cookies.get("np_oidc_transaction")
    assert transaction

    first = client.get(
        "/api/v1/auth/callback",
        params={"state": query["state"][0], "code": "valid-code"},
        follow_redirects=False,
    )
    assert first.status_code == 303
    client.cookies.set("np_oidc_transaction", transaction, path="/api/v1/auth/callback")
    replay = client.get(
        "/api/v1/auth/callback",
        params={"state": query["state"][0], "code": "valid-code"},
        follow_redirects=False,
    )
    assert replay.status_code == 401
    assert replay.json()["code"] == "OIDC_STATE_INVALID"

    missing = route_client().get("/api/v1/auth/callback")
    assert missing.status_code == 401
    assert missing.json()["code"] == "OIDC_CALLBACK_INVALID"


def test_logout_requires_csrf_and_trusted_origin() -> None:
    client = route_client()
    authenticate(client)
    csrf = client.get("/api/v1/auth/csrf").json()["csrf_token"]

    missing = client.post("/api/v1/auth/logout", headers={"Origin": "http://localhost:5173"})
    assert missing.status_code == 403
    assert missing.json()["code"] == "CSRF_REQUIRED"
    untrusted = client.post(
        "/api/v1/auth/logout",
        headers={"Origin": "https://evil.example", "X-CSRF-Token": csrf},
    )
    assert untrusted.status_code == 403
    assert untrusted.json()["code"] == "ORIGIN_DENIED"
    mismatch = client.post(
        "/api/v1/auth/logout",
        headers={
            "Origin": "http://localhost:5173",
            "X-CSRF-Token": "wrong-token",
        },
    )
    assert mismatch.status_code == 403
    assert mismatch.json()["code"] == "CSRF_INVALID"
    assert client.get("/api/v1/auth/session").status_code == 200


def test_cookie_policy_differs_only_by_tls_environment() -> None:
    development = route_client()
    login = development.get("/api/v1/auth/login", follow_redirects=False)
    cookie = login.headers["set-cookie"].lower()
    assert "httponly" in cookie
    assert "samesite=lax" in cookie
    assert "secure" not in cookie

    production = route_client(secure=True)
    secure_login = production.get("/api/v1/auth/login", follow_redirects=False)
    secure_cookie = secure_login.headers["set-cookie"].lower()
    assert "httponly" in secure_cookie
    assert "samesite=lax" in secure_cookie
    assert "secure" in secure_cookie


def test_identity_openapi_contract_has_no_password_or_role_input() -> None:
    schema = route_client().get("/openapi.json").json()
    auth_paths = {path for path in schema["paths"] if path.startswith("/api/v1/auth/")}
    assert auth_paths == {
        "/api/v1/auth/login",
        "/api/v1/auth/callback",
        "/api/v1/auth/session",
        "/api/v1/auth/csrf",
        "/api/v1/auth/logout",
        "/api/v1/auth/me",
    }
    for path in auth_paths:
        for method, spec in schema["paths"][path].items():
            inputs = (str(spec.get("parameters", [])) + str(spec.get("requestBody", {}))).lower()
            assert "password" not in inputs
            assert "role" not in inputs


def test_second_login_rotates_and_revokes_previous_cookie() -> None:
    client = route_client()
    authenticate(client)
    old_cookie = client.cookies.get("np_session")
    assert old_cookie
    authenticate(client)
    new_cookie = client.cookies.get("np_session")
    assert new_cookie and new_cookie != old_cookie
    client.cookies.clear()
    client.cookies.set("np_session", old_cookie)
    assert client.get("/api/v1/auth/session").status_code == 401


def test_callback_log_excludes_sensitive_query_values(caplog: pytest.LogCaptureFixture) -> None:
    client = route_client()
    with caplog.at_level("INFO", logger="neuroproctor.request"):
        client.get("/api/v1/auth/callback?state=private-state-value&code=private-code-value")
    assert "private-state-value" not in caplog.text
    assert "private-code-value" not in caplog.text
