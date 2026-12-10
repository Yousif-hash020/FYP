from __future__ import annotations

import asyncio
import hmac
import json
import time
from typing import Any, Protocol
from urllib.parse import urlencode, urlparse, urlunparse

import httpx
import jwt
from pydantic import BaseModel, ConfigDict, HttpUrl

from neuroproctor.common.config import Settings
from neuroproctor.modules.identity.models import VerifiedIdentity


class OIDCValidationError(Exception):
    pass


class OIDCProvider(Protocol):
    async def authorization_url(self, state: str, nonce: str, code_challenge: str) -> str: ...

    async def exchange_code(
        self, code: str, code_verifier: str, expected_nonce: str
    ) -> VerifiedIdentity: ...


class DiscoveryDocument(BaseModel):
    model_config = ConfigDict(extra="ignore")

    issuer: str
    authorization_endpoint: HttpUrl
    token_endpoint: HttpUrl
    jwks_uri: HttpUrl


class OIDCProviderClient:
    def __init__(self, settings: Settings, http_client: httpx.AsyncClient | None = None) -> None:
        if not settings.oidc_issuer:
            raise ValueError("OIDC issuer is not configured")
        self._settings = settings
        self._issuer = settings.oidc_issuer.rstrip("/")
        self._client = http_client or httpx.AsyncClient(
            timeout=httpx.Timeout(settings.oidc_http_timeout_seconds), follow_redirects=False
        )
        self._discovery: tuple[float, DiscoveryDocument] | None = None
        self._jwks: tuple[float, dict[str, Any]] | None = None
        self._lock = asyncio.Lock()

    async def close(self) -> None:
        await self._client.aclose()

    async def authorization_url(self, state: str, nonce: str, code_challenge: str) -> str:
        try:
            document = await self._get_discovery()
        except OIDCValidationError:
            raise
        except (httpx.HTTPError, ValueError) as exc:
            raise OIDCValidationError("OIDC discovery failed") from exc
        query = urlencode(
            {
                "response_type": "code",
                "client_id": self._settings.oidc_client_id,
                "redirect_uri": self._settings.oidc_redirect_uri,
                "scope": "openid profile email",
                "state": state,
                "nonce": nonce,
                "code_challenge": code_challenge,
                "code_challenge_method": "S256",
            }
        )
        return f"{document.authorization_endpoint}?{query}"

    async def exchange_code(
        self, code: str, code_verifier: str, expected_nonce: str
    ) -> VerifiedIdentity:
        try:
            document = await self._get_discovery()
        except (httpx.HTTPError, ValueError) as exc:
            raise OIDCValidationError("OIDC discovery failed") from exc
        payload = {
            "grant_type": "authorization_code",
            "code": code,
            "client_id": self._settings.oidc_client_id,
            "redirect_uri": self._settings.oidc_redirect_uri,
            "code_verifier": code_verifier,
        }
        if self._settings.oidc_client_secret is not None:
            payload["client_secret"] = self._settings.oidc_client_secret.get_secret_value()
        try:
            token_response = await self._json_request(
                "POST", self._backchannel_url(str(document.token_endpoint)), data=payload
            )
            if not isinstance(token_response, dict):
                raise OIDCValidationError("OIDC token response is invalid")
            id_token = token_response.get("id_token")
            if not isinstance(id_token, str) or len(id_token) > 65536:
                raise OIDCValidationError("OIDC token response did not contain an ID token")
            claims = await self._decode_id_token(id_token, document)
        except OIDCValidationError:
            raise
        except (httpx.HTTPError, ValueError, jwt.PyJWTError) as exc:
            raise OIDCValidationError("OIDC token validation failed") from exc

        nonce = claims.get("nonce")
        if not isinstance(nonce, str) or not hmac.compare_digest(
            nonce.encode(), expected_nonce.encode()
        ):
            raise OIDCValidationError("OIDC nonce validation failed")
        subject = claims.get("sub")
        if not isinstance(subject, str) or not subject:
            raise OIDCValidationError("OIDC subject is missing")
        authenticated_at = claims.get("auth_time", claims.get("iat"))
        if not isinstance(authenticated_at, int):
            raise OIDCValidationError("OIDC authentication time is missing")
        name = claims.get("name") or claims.get("preferred_username") or subject
        email = claims.get("email")
        if (isinstance(claims.get("aud"), list) or "azp" in claims) and (
            claims.get("azp") != self._settings.oidc_client_id
        ):
            raise OIDCValidationError("OIDC authorized party validation failed")
        return VerifiedIdentity(
            issuer=self._issuer,
            subject=subject,
            display_name=str(name),
            email=str(email)
            if isinstance(email, str) and claims.get("email_verified") is True
            else None,
            authenticated_at=authenticated_at,
        )

    async def _decode_id_token(self, encoded: str, document: DiscoveryDocument) -> dict[str, Any]:
        header = jwt.get_unverified_header(encoded)
        algorithm = header.get("alg")
        key_id = header.get("kid")
        if (
            algorithm not in self._settings.oidc_allowed_algorithms
            or not isinstance(key_id, str)
            or len(key_id) > 256
        ):
            raise OIDCValidationError("ID token algorithm or key identifier is not allowed")
        key = await self._find_key(self._backchannel_url(str(document.jwks_uri)), key_id)
        try:
            decoded = jwt.decode(
                encoded,
                key=key,
                algorithms=self._settings.oidc_allowed_algorithms,
                audience=self._settings.oidc_client_id,
                issuer=self._issuer,
                leeway=30,
                options={"require": ["exp", "iat", "iss", "aud", "sub", "nonce"]},
            )
        except jwt.PyJWTError as exc:
            raise OIDCValidationError("ID token claims or signature are invalid") from exc
        return dict(decoded)

    async def _find_key(self, jwks_uri: str, key_id: str) -> Any:
        for force in (False, True):
            key_set = await self._get_jwks(jwks_uri, force=force)
            for item in key_set.get("keys", []):
                if (
                    isinstance(item, dict)
                    and item.get("kid") == key_id
                    and item.get("use", "sig") == "sig"
                    and item.get("alg", "RS256") in self._settings.oidc_allowed_algorithms
                    and isinstance(item.get("key_ops", ["verify"]), list)
                    and "verify" in item.get("key_ops", ["verify"])
                ):
                    return jwt.PyJWK.from_dict(item).key
        raise OIDCValidationError("No trusted signing key matched the ID token")

    async def _get_discovery(self) -> DiscoveryDocument:
        now = time.monotonic()
        if self._discovery and self._discovery[0] > now:
            return self._discovery[1]
        async with self._lock:
            if self._discovery and self._discovery[0] > now:
                return self._discovery[1]
            self._validate_endpoint(self._issuer)
            discovery_url = self._backchannel_url(
                f"{self._issuer}/.well-known/openid-configuration"
            )
            document = DiscoveryDocument.model_validate(
                await self._json_request("GET", discovery_url)
            )
            if document.issuer.rstrip("/") != self._issuer:
                raise OIDCValidationError("OIDC discovery issuer mismatch")
            for endpoint in (
                document.authorization_endpoint,
                document.token_endpoint,
                document.jwks_uri,
            ):
                self._validate_endpoint(str(endpoint))
            self._discovery = (
                now + self._settings.oidc_cache_ttl_seconds,
                document,
            )
            return document

    async def _get_jwks(self, uri: str, *, force: bool) -> dict[str, Any]:
        now = time.monotonic()
        if not force and self._jwks and self._jwks[0] > now:
            return self._jwks[1]
        result = await self._json_request("GET", uri)
        if not isinstance(result, dict) or not isinstance(result.get("keys"), list):
            raise OIDCValidationError("OIDC JWKS response is invalid")
        if len(result["keys"]) > 64:
            raise OIDCValidationError("OIDC JWKS key limit exceeded")
        self._jwks = (now + self._settings.oidc_cache_ttl_seconds, result)
        return result

    async def _json_request(self, method: str, uri: str, data: dict[str, str] | None = None) -> Any:
        # IdP metadata and token responses are untrusted and must be bounded.
        async with self._client.stream(method, uri, data=data) as response:
            response.raise_for_status()
            body = bytearray()
            async for chunk in response.aiter_bytes(chunk_size=16384):
                if len(body) + len(chunk) > 1048576:
                    raise OIDCValidationError("OIDC response size limit exceeded")
                body.extend(chunk)
            return json.loads(body)

    def _validate_endpoint(self, url: str) -> None:
        parsed = urlparse(url)
        backchannel = (
            urlparse(self._settings.oidc_backchannel_base_url)
            if self._settings.oidc_backchannel_base_url
            else None
        )
        is_explicit_development_endpoint = self._settings.environment in {
            "development",
            "test",
        } and (
            parsed.hostname in {"localhost", "127.0.0.1"}
            or (
                backchannel is not None
                and parsed.hostname == backchannel.hostname
                and parsed.port == backchannel.port
            )
        )
        if parsed.scheme != "https" and not is_explicit_development_endpoint:
            raise OIDCValidationError("OIDC endpoints must use HTTPS")
        if parsed.username or parsed.password or parsed.fragment:
            raise OIDCValidationError("OIDC endpoint is malformed")

    def _backchannel_url(self, public_url: str) -> str:
        if not self._settings.oidc_backchannel_base_url:
            return public_url
        public = urlparse(public_url)
        internal = urlparse(self._settings.oidc_backchannel_base_url)
        rewritten = urlunparse(
            (internal.scheme, internal.netloc, public.path, public.params, public.query, "")
        )
        self._validate_endpoint(rewritten)
        return rewritten
