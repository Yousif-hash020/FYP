"""Bounded authenticated metadata dispatch to the private media worker."""

import hashlib
import hmac
import secrets
import time

import httpx
from pydantic import SecretStr

from neuroproctor.common.config import Settings
from neuroproctor.common.errors import ApiError
from neuroproctor.modules.authorization.repository import AuthorizationRepository
from neuroproctor.modules.evidence.models import Recording
from neuroproctor.modules.evidence.sealing import EvidenceSealer
from neuroproctor.modules.identity.models import UserSession


def authenticate(secret: SecretStr, path: str, timestamp: str, nonce: str, body: bytes) -> str:
    value = (
        path + "\n" + timestamp + "\n" + nonce + "\n" + hashlib.sha256(body).hexdigest()
    ).encode()
    return hmac.new(secret.get_secret_value().encode(), value, hashlib.sha256).hexdigest()


class EvidenceDispatcher:
    def __init__(self, settings: Settings, sealer: EvidenceSealer, access: AuthorizationRepository):
        if settings.evidence_worker_secret is None or settings.evidence_worker_url is None:
            raise ValueError("Private worker is not configured")
        self.secret, self.sealer, self.access = settings.evidence_worker_secret, sealer, access
        self.client = httpx.AsyncClient(
            base_url=settings.evidence_worker_url,
            timeout=5,
            trust_env=False,
            follow_redirects=False,
        )

    async def close(self) -> None:
        await self.client.aclose()

    async def send(self, current: UserSession, row: Recording, action: str) -> None:
        async with self.access.transaction(current) as tx:
            tenant = tx.principal.institution_id
        body = {
            "institution_id": str(tenant),
            "recording_id": str(row.id),
            "authorization": self.sealer.wrap_session(current.session_id, tenant, row.id).hex(),
        }
        request = self.client.build_request("POST", "/private/" + action, json=body)
        timestamp, nonce = str(int(time.time())), secrets.token_hex(16)
        request.headers.update(
            {
                "X-Worker-Time": timestamp,
                "X-Worker-Nonce": nonce,
                "X-Worker-Signature": authenticate(
                    self.secret, request.url.path, timestamp, nonce, request.content
                ),
            }
        )
        try:
            response = await self.client.send(request)
            if response.status_code not in {200, 202}:
                raise ApiError(
                    "RECORDING_WORKER_UNAVAILABLE",
                    "Private media worker did not accept the job",
                    503,
                )
        except httpx.HTTPError:
            raise ApiError(
                "RECORDING_WORKER_UNAVAILABLE", "Private media worker is unavailable", 503
            ) from None

    async def start(self, current: UserSession, row: Recording) -> None:
        if row.state in {"REQUESTED", "RECORDING"}:
            await self.send(current, row, "start")

    async def delete(self, current: UserSession, row: Recording) -> None:
        if row.state == "DELETING":
            await self.send(current, row, "delete")
