"""Bounded private S3 data-plane adapter with fixed operator credentials/origin."""

import hashlib
import hmac
import logging
import re
from datetime import UTC, datetime
from urllib.parse import urlsplit

import httpx
from pydantic import SecretStr

from neuroproctor.common.errors import ApiError
from neuroproctor.modules.evidence.sealing import MAX_SEGMENT_BYTES


class PrivateObjectStore:
    def __init__(
        self,
        endpoint: str,
        bucket: str,
        access_key: str,
        secret: SecretStr,
        *,
        region: str = "us-east-1",
        development: bool = False,
    ):
        url = urlsplit(endpoint)
        if (
            url.scheme not in {"http", "https"}
            or not url.hostname
            or url.username is not None
            or url.password is not None
            or url.path not in {"", "/"}
            or url.query
            or url.fragment
            or (url.scheme != "https" and not development)
            or re.fullmatch(r"[a-z0-9][a-z0-9-]{1,61}[a-z0-9]", bucket) is None
            or re.fullmatch(r"[A-Za-z0-9_-]{3,64}", access_key) is None
            or re.fullmatch(r"[a-z0-9-]{1,32}", region) is None
            or len(secret.get_secret_value()) < 16
        ):
            raise ValueError("Private evidence storage configuration is invalid")
        self.endpoint, self.bucket, self.access_key = endpoint.rstrip("/"), bucket, access_key
        self.secret, self.region = secret, region
        self.client = httpx.AsyncClient(
            timeout=httpx.Timeout(5.0, connect=2.0),
            follow_redirects=False,
            trust_env=False,
            limits=httpx.Limits(max_connections=4, max_keepalive_connections=2),
        )

    async def close(self) -> None:
        await self.client.aclose()

    def headers(self, method: str, key: str, payload: bytes, at: datetime) -> dict[str, str]:
        if method not in {"PUT", "GET", "DELETE", "HEAD"} or (
            re.fullmatch(r"[0-9a-f]{32}/[0-9a-f]{32}/[0-9a-f]{32}\.enc", key) is None
            and not (method == "PUT" and key == "")
        ):
            raise ValueError("Only exact owned evidence object operations are supported")
        at = at.astimezone(UTC)
        stamp, date = at.strftime("%Y%m%dT%H%M%SZ"), at.strftime("%Y%m%d")
        digest = hashlib.sha256(payload).hexdigest()
        host = urlsplit(self.endpoint).netloc
        signed = "host;x-amz-content-sha256;x-amz-date"
        canonical_headers = f"host:{host}\nx-amz-content-sha256:{digest}\nx-amz-date:{stamp}\n"
        uri = f"/{self.bucket}/{key}" if key else f"/{self.bucket}"
        request = f"{method}\n{uri}\n\n{canonical_headers}\n{signed}\n{digest}"
        credential_scope = f"{date}/{self.region}/s3/aws4_request"
        to_sign = (
            f"AWS4-HMAC-SHA256\n{stamp}\n{credential_scope}\n"
            f"{hashlib.sha256(request.encode()).hexdigest()}"
        )
        signing = ("AWS4" + self.secret.get_secret_value()).encode()
        for part in (date, self.region, "s3", "aws4_request"):
            signing = hmac.new(signing, part.encode(), hashlib.sha256).digest()
        signature = hmac.new(signing, to_sign.encode(), hashlib.sha256).hexdigest()
        return {
            "Host": host,
            "X-Amz-Date": stamp,
            "X-Amz-Content-Sha256": digest,
            "Authorization": f"AWS4-HMAC-SHA256 Credential={self.access_key}/{credential_scope}, "
            f"SignedHeaders={signed}, Signature={signature}",
        }

    async def _request(self, method: str, key: str, payload: bytes = b"") -> bytes:
        if not key:
            raise ValueError("Object operations require an exact evidence key")
        if len(payload) > MAX_SEGMENT_BYTES + 16:
            raise ValueError("Encrypted evidence segment exceeds its limit")
        headers = self.headers(method, key, payload, datetime.now(UTC))
        if method == "PUT":
            headers.update({"Content-Type": "application/octet-stream", "If-None-Match": "*"})
        try:
            async with self.client.stream(
                method, self.endpoint + f"/{self.bucket}/{key}", headers=headers, content=payload
            ) as response:
                if method == "DELETE" and response.status_code == 404:
                    return b""
                if response.status_code not in {200, 204}:
                    detail = bytearray()
                    async for part in response.aiter_bytes(chunk_size=512):
                        if len(detail) + len(part) > 4096:
                            break
                        detail.extend(part)
                    code = re.search(rb"<Code>([A-Za-z0-9_]{1,64})</Code>", detail)
                    category = "OTHER"
                    if code and code[1] in {
                        b"AccessDenied",
                        b"SignatureDoesNotMatch",
                        b"NoSuchBucket",
                        b"PreconditionFailed",
                        b"InternalError",
                    }:
                        category = code[1].decode("ascii")
                    logging.getLogger("neuroproctor.evidence").warning(
                        "evidence_storage_failed method=%s status=%s category=%s",
                        method,
                        response.status_code,
                        category,
                    )
                    raise ApiError(
                        "EVIDENCE_STORAGE_UNAVAILABLE", "Evidence storage is unavailable", 503
                    )
                result = bytearray()
                if method == "GET":
                    async for part in response.aiter_bytes(chunk_size=65536):
                        if len(result) + len(part) > MAX_SEGMENT_BYTES + 16:
                            raise ApiError(
                                "EVIDENCE_INTEGRITY_FAILED", "Evidence integrity check failed", 409
                            )
                        result.extend(part)
                return bytes(result)
        except httpx.HTTPError:
            raise ApiError(
                "EVIDENCE_STORAGE_UNAVAILABLE", "Evidence storage is unavailable", 503
            ) from None

    async def put(self, key: str, payload: bytes) -> None:
        if len(payload) <= 16:
            raise ValueError("Evidence ciphertext must contain authenticated content")
        await self._request("PUT", key, payload)

    async def bootstrap_bucket(self) -> None:
        # Used only with the setup identity; runtime roles cannot create buckets.
        try:
            response = await self.client.put(
                self.endpoint + f"/{self.bucket}",
                headers=self.headers("PUT", "", b"", datetime.now(UTC)),
                content=b"",
            )
            if response.status_code not in {200, 204}:
                raise ApiError(
                    "EVIDENCE_STORAGE_UNAVAILABLE", "Evidence bucket bootstrap failed", 503
                )
        except httpx.HTTPError:
            raise ApiError(
                "EVIDENCE_STORAGE_UNAVAILABLE", "Evidence bucket bootstrap failed", 503
            ) from None

    async def get(self, key: str) -> bytes:
        return await self._request("GET", key)

    async def delete(self, key: str) -> None:
        await self._request("DELETE", key)
