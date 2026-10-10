from __future__ import annotations

import asyncio
import json
import time
from collections.abc import Callable
from typing import Any

import httpx
import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa
from jwt.algorithms import RSAAlgorithm

from neuroproctor.common.config import Settings
from neuroproctor.modules.identity.oidc import OIDCProviderClient, OIDCValidationError

ISSUER = "https://idp.example/realms/neuroproctor"
CLIENT_ID = "neuroproctor-web"


def settings() -> Settings:
    return Settings(
        environment="test",
        oidc_issuer=ISSUER,
        oidc_client_id=CLIENT_ID,
        oidc_redirect_uri="http://localhost:8000/api/v1/auth/callback",
    )


def jwk(private_key: rsa.RSAPrivateKey, kid: str) -> dict[str, Any]:
    encoded = RSAAlgorithm.to_jwk(private_key.public_key(), as_dict=True)
    result: dict[str, Any] = encoded
    result["kid"] = kid
    result["alg"] = "RS256"
    result["use"] = "sig"
    return result


def claims(**overrides: Any) -> dict[str, Any]:
    now = int(time.time())
    result: dict[str, Any] = {
        "iss": ISSUER,
        "aud": CLIENT_ID,
        "sub": "subject-1",
        "nonce": "expected-nonce",
        "iat": now,
        "auth_time": now,
        "exp": now + 300,
        "name": "Synthetic Student",
        "email": "student@example.invalid",
        "email_verified": True,
    }
    result.update(overrides)
    return result


def token(
    private_key: rsa.RSAPrivateKey,
    *,
    kid: str = "key-1",
    payload: dict[str, Any] | None = None,
) -> str:
    return jwt.encode(payload or claims(), private_key, algorithm="RS256", headers={"kid": kid})


def transport(
    encoded_token: str,
    keys: Callable[[], list[dict[str, Any]]],
) -> httpx.MockTransport:
    discovery = {
        "issuer": ISSUER,
        "authorization_endpoint": f"{ISSUER}/protocol/openid-connect/auth",
        "token_endpoint": f"{ISSUER}/protocol/openid-connect/token",
        "jwks_uri": f"{ISSUER}/protocol/openid-connect/certs",
    }

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path.endswith("/.well-known/openid-configuration"):
            return httpx.Response(200, json=discovery)
        if request.url.path.endswith("/token"):
            body = request.content.decode()
            assert "code_verifier=verifier" in body
            assert "grant_type=authorization_code" in body
            return httpx.Response(200, json={"id_token": encoded_token})
        if request.url.path.endswith("/certs"):
            return httpx.Response(200, json={"keys": keys()})
        return httpx.Response(404)

    return httpx.MockTransport(handler)


def exchange(encoded_token: str, keys: Callable[[], list[dict[str, Any]]]) -> None:
    async def scenario() -> None:
        async with httpx.AsyncClient(transport=transport(encoded_token, keys)) as client:
            provider = OIDCProviderClient(settings(), client)
            identity = await provider.exchange_code(
                "authorization-code", "verifier", "expected-nonce"
            )
            assert identity.subject == "subject-1"
            assert identity.email == "student@example.invalid"

    asyncio.run(scenario())


def rejected_exchange(encoded_token: str, keys: Callable[[], list[dict[str, Any]]]) -> None:
    async def scenario() -> None:
        async with httpx.AsyncClient(transport=transport(encoded_token, keys)) as client:
            provider = OIDCProviderClient(settings(), client)
            with pytest.raises(OIDCValidationError):
                await provider.exchange_code("authorization-code", "verifier", "expected-nonce")

    asyncio.run(scenario())


def test_valid_token_and_authorization_url_use_pkce() -> None:
    private_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    exchange(token(private_key), lambda: [jwk(private_key, "key-1")])

    async def scenario() -> None:
        mock = transport(token(private_key), lambda: [jwk(private_key, "key-1")])
        async with httpx.AsyncClient(transport=mock) as client:
            provider = OIDCProviderClient(settings(), client)
            url = await provider.authorization_url("state-value", "nonce-value", "pkce-value")
            assert "response_type=code" in url
            assert "code_challenge=pkce-value" in url
            assert "code_challenge_method=S256" in url
            assert "state=state-value" in url
            assert "nonce=nonce-value" in url

    asyncio.run(scenario())


@pytest.mark.parametrize(
    "override",
    [
        {"nonce": "substituted"},
        {"nonce": "متبادل"},
        {"aud": "another-client"},
        {"iss": "https://attacker.example"},
        {"exp": 1},
        {"iat": int(time.time()) + 3600},
        {"aud": [CLIENT_ID, "other-client"], "azp": "other-client"},
    ],
)
def test_invalid_token_claims_are_denied(override: dict[str, Any]) -> None:
    private_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    rejected_exchange(
        token(private_key, payload=claims(**override)),
        lambda: [jwk(private_key, "key-1")],
    )


def test_signature_and_unknown_key_substitution_are_denied() -> None:
    trusted = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    attacker = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    rejected_exchange(token(attacker), lambda: [jwk(trusted, "key-1")])
    rejected_exchange(token(attacker, kid="unknown-key"), lambda: [jwk(trusted, "key-1")])


def test_missing_required_claim_is_denied() -> None:
    private_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    payload = claims()
    del payload["sub"]
    rejected_exchange(token(private_key, payload=payload), lambda: [jwk(private_key, "key-1")])


def test_jwks_rotation_refreshes_once_for_a_new_kid() -> None:
    old_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    new_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    calls = 0

    def rotating_keys() -> list[dict[str, Any]]:
        nonlocal calls
        calls += 1
        return [jwk(old_key, "old-key")] if calls == 1 else [jwk(new_key, "new-key")]

    exchange(token(new_key, kid="new-key"), rotating_keys)
    assert calls == 2


def test_discovery_issuer_mismatch_and_insecure_remote_endpoint_are_denied() -> None:
    documents = [
        {
            "issuer": "https://different.example",
            "authorization_endpoint": f"{ISSUER}/auth",
            "token_endpoint": f"{ISSUER}/token",
            "jwks_uri": f"{ISSUER}/certs",
        },
        {
            "issuer": ISSUER,
            "authorization_endpoint": "http://remote.example/auth",
            "token_endpoint": f"{ISSUER}/token",
            "jwks_uri": f"{ISSUER}/certs",
        },
    ]

    async def scenario(document: dict[str, str]) -> None:
        def handler(request: httpx.Request) -> httpx.Response:
            del request
            return httpx.Response(200, content=json.dumps(document))

        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
            provider = OIDCProviderClient(settings(), client)
            with pytest.raises(OIDCValidationError):
                await provider.authorization_url("state", "nonce", "challenge")

    for document in documents:
        asyncio.run(scenario(document))


def test_oversized_provider_response_is_rejected() -> None:
    async def scenario() -> None:
        def handler(request: httpx.Request) -> httpx.Response:
            del request
            return httpx.Response(200, content=b" " * 1048577)

        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
            provider = OIDCProviderClient(settings(), client)
            with pytest.raises(OIDCValidationError, match="size limit"):
                await provider.authorization_url("state", "nonce", "challenge")

    asyncio.run(scenario())
