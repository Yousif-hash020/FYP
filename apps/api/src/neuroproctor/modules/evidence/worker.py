"""Private bounded recorder and replay data plane. Never mount on the core API."""

import asyncio
import hmac
import logging
import secrets
import time
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Annotated, cast
from uuid import UUID

from fastapi import Depends, FastAPI, Request, Response, WebSocket
from pydantic import BaseModel, ConfigDict, Field, SecretStr
from starlette.responses import FileResponse, JSONResponse
from starlette.websockets import WebSocketDisconnect
from websockets.asyncio.client import connect
from websockets.exceptions import WebSocketException

from neuroproctor.common.body_limit import RequestBodyLimitMiddleware
from neuroproctor.common.errors import ApiError, api_error_handler
from neuroproctor.modules.attempts.evidence_access import RecordingSource
from neuroproctor.modules.evidence.browser import RecordingBrowser
from neuroproctor.modules.evidence.dispatch import authenticate
from neuroproctor.modules.evidence.models import Recording
from neuroproctor.modules.evidence.repository import RecordingRepository
from neuroproctor.modules.evidence.sealing import MAX_SEGMENT_BYTES, EvidenceIntegrityError
from neuroproctor.modules.evidence.storage import PrivateObjectStore
from neuroproctor.modules.evidence.video_container import require_video_webm
from neuroproctor.modules.identity.models import UserSession
from neuroproctor.modules.identity.service import IdentityService
from neuroproctor.modules.media.control import LiveKitControl
from neuroproctor.modules.media.guard import MediaLeaseStore
from neuroproctor.modules.media.recording_access import RecordingRoomAccess
from neuroproctor.modules.media.signaling import (
    SIGNAL_LIMIT,
    parameters,
    sanitize_binary_response,
    sanitize_request,
    sanitize_response,
)


class Dispatch(BaseModel):
    model_config = ConfigDict(extra="forbid")
    institution_id: UUID
    recording_id: UUID
    authorization: str = Field(min_length=58, max_length=2104, pattern="^[0-9a-f]+$")


@dataclass
class Job:
    current: UserSession
    tenant: UUID
    recording: Recording
    cookie: str = field(default_factory=lambda: secrets.token_urlsafe(48))
    task: asyncio.Task[None] | None = None
    connected: bool = False
    uploaded: bool = False


def create_worker_app(
    repo: RecordingRepository,
    identity: IdentityService,
    rooms: RecordingRoomAccess,
    control: LiveKitControl,
    leases: MediaLeaseStore,
    writer: PrivateObjectStore,
    reader: PrivateObjectStore,
    secret: SecretStr,
    static: Path,
    runner: Path,
    origin: str,
    sfu_origin: str,
) -> FastAPI:
    jobs: dict[UUID, Job] = {}
    nonces: dict[str, float] = {}
    browser_worker = RecordingBrowser(runner)
    quiet = logging.Logger("neuroproctor.private-recorder-transport", level=logging.CRITICAL + 1)

    async def run(job: Job) -> None:
        try:
            outcome, phase = await browser_worker.record(origin, job.recording.id, job.cookie)
            log = logging.getLogger("neuroproctor.evidence")
            report = log.info if outcome == "COMPLETE" else log.warning
            report(
                "recording_browser_outcome=%s phase=%s uploaded=%s",
                outcome,
                phase,
                job.uploaded,
            )
            await repo.finish(
                await identity.session(job.current.session_id),
                job.recording.id,
                failed=outcome != "COMPLETE" or not job.uploaded,
            )
        except (ApiError, TimeoutError, OSError, EvidenceIntegrityError):
            # No subprocess output, transport details, cookies or frames in logs.
            logging.getLogger("neuroproctor.evidence").warning("recording_worker_ended")
            try:
                await repo.finish(job.current, job.recording.id, failed=True)
            except ApiError:
                # Fresh metadata reads reconcile an expired abandoned job. Loss
                # of original authority never creates a synthetic worker identity.
                logging.getLogger("neuroproctor.evidence").warning(
                    "recording_reconciliation_pending"
                )
        finally:
            jobs.pop(job.recording.id, None)

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        await browser_worker.start()
        try:
            yield
        finally:
            pending = [job.task for job in jobs.values() if job.task is not None]
            for task in pending:
                task.cancel()
            await asyncio.gather(*pending, return_exceptions=True)
            await browser_worker.close()

    app = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)
    app.add_middleware(RequestBodyLimitMiddleware, max_bytes=MAX_SEGMENT_BYTES)

    async def failure(request: Request, exc: Exception) -> JSONResponse:
        if isinstance(exc, ApiError):
            logging.getLogger("neuroproctor.evidence").warning(
                "private_worker_denied code=%s status=%s",
                exc.code,
                exc.status_code,
            )
        return await api_error_handler(request, exc)

    app.add_exception_handler(ApiError, failure)
    app.state.jobs = jobs
    app.state.browser = browser_worker

    async def admission(request: Request) -> Dispatch:
        raw = await request.body()
        stamp = request.headers.get("X-Worker-Time", "")
        nonce = request.headers.get("X-Worker-Nonce", "")
        signature = request.headers.get("X-Worker-Signature", "")
        at = time.time()
        if (
            len(raw) > 4096
            or not stamp.isascii()
            or not stamp.isdigit()
            or len(stamp) > 12
            or abs(at - int(stamp)) > 10
            or len(nonce) != 32
            or any(c not in "0123456789abcdef" for c in nonce)
            or len(signature) != 64
            or any(c not in "0123456789abcdef" for c in signature)
            or not hmac.compare_digest(
                signature, authenticate(secret, request.url.path, stamp, nonce, raw)
            )
        ):
            raise ApiError("AUTHORIZATION_DENIED", "Private worker authentication failed", 403)
        for previous in list(nonces):
            if nonces[previous] < at:
                del nonces[previous]
        if nonce in nonces or len(nonces) >= 1000:
            raise ApiError("AUTHORIZATION_DENIED", "Private request cannot be admitted", 403)
        nonces[nonce] = at + 21
        try:
            return Dispatch.model_validate_json(raw)
        except ValueError:
            raise ApiError("REQUEST_INVALID", "Private job metadata is invalid", 400) from None

    async def owner(body: Dispatch) -> UserSession:
        try:
            cookie = repo.sealer.unwrap_session(
                bytes.fromhex(body.authorization), body.institution_id, body.recording_id
            )
            current = await identity.session(cookie)
            async with repo.access.transaction(current) as tx:
                if tx.principal.institution_id != body.institution_id:
                    raise ApiError("AUTHORIZATION_DENIED", "Private job scope is unavailable", 403)
            return current
        except EvidenceIntegrityError:
            raise ApiError(
                "AUTHORIZATION_DENIED", "Private job authorization is invalid", 403
            ) from None

    @app.post("/private/start", status_code=202)
    async def start(body: Annotated[Dispatch, Depends(admission)]) -> dict[str, str]:
        current = await owner(body)
        if body.recording_id in jobs:
            await repo.worker(current, body.recording_id)
            return {"state": "ACCEPTED"}
        if len(jobs) >= 2 or not browser_worker.ready:
            raise ApiError("RESOURCE_LIMIT", "Private recorder is at capacity", 503)
        tenant, row = await repo.worker(current, body.recording_id, claim=True)
        job = Job(current, tenant, row)
        jobs[row.id] = job
        job.task = asyncio.create_task(run(job))
        return {"state": "ACCEPTED"}

    @app.post("/private/delete")
    async def delete(body: Annotated[Dispatch, Depends(admission)]) -> dict[str, str]:
        current = await owner(body)
        keys = await repo.deletion_assets(current, body.recording_id)
        for key in keys:
            await writer.delete(key)
        await repo.deleted(current, body.recording_id)
        return {"state": "DELETED"}

    def job_for(request: Request, recording_id: UUID) -> Job:
        job = jobs.get(recording_id)
        cookie = request.cookies.get("np_recorder", "")
        if job is None or not hmac.compare_digest(cookie.encode(), job.cookie.encode()):
            raise ApiError("AUTHORIZATION_DENIED", "Private recording session is unavailable", 403)
        return job

    @app.get("/jobs/{recording_id}")
    async def page(recording_id: UUID, request: Request) -> Response:
        job_for(request, recording_id)
        return Response(
            "<!doctype html><title>Private synthetic recorder</title>"
            '<script type="module" src="/recording.js"></script>',
            media_type="text/html",
            headers={
                "Cache-Control": "no-store",
                "Content-Security-Policy": (
                    "default-src 'self'; connect-src 'self' ws: wss:; media-src blob:"
                ),
            },
        )

    @app.get("/recording.js")
    async def script() -> FileResponse:
        return FileResponse(static / "recording.js", media_type="text/javascript")

    @app.get("/jobs/{recording_id}/plan")
    async def plan(recording_id: UUID, request: Request) -> dict[str, object]:
        job = job_for(request, recording_id)
        current = await identity.session(job.current.session_id)
        _, row = await repo.worker(current, recording_id)
        return {"id": str(row.id), "source": row.source, "deadline": row.deadline.isoformat()}

    @app.post("/jobs/{recording_id}/segment", status_code=204)
    async def segment(recording_id: UUID, request: Request) -> Response:
        job = job_for(request, recording_id)
        if request.headers.get("origin") != origin or job.uploaded:
            raise ApiError("AUTHORIZATION_DENIED", "Private segment cannot be admitted", 403)
        payload = await request.body()
        try:
            require_video_webm(payload)
            captured_at = datetime.fromisoformat(request.headers.get("X-Captured-At", ""))
            elapsed = int(request.headers.get("X-Elapsed-Ms", ""))
            encrypted, manifest, signature = repo.sealer.seal(
                payload,
                institution_id=job.tenant,
                recording_id=recording_id,
                segment_id=recording_id,
                source=cast(RecordingSource, job.recording.source),
                media_type="video/webm",
                start_ms=0,
                end_ms=elapsed,
                captured_at=captured_at,
            )
        except (ValueError, EvidenceIntegrityError):
            raise ApiError(
                "EVIDENCE_SEGMENT_INVALID", "Private recording segment is invalid", 400
            ) from None
        current = await identity.session(job.current.session_id)
        # Metadata admission precedes the store operation; final commit rechecks
        # current authority. A failed commit deletes only this exact owned object.
        if len(payload) < 4 or payload[:4] != b"\x1a\x45\xdf\xa3":
            raise ApiError("EVIDENCE_SEGMENT_INVALID", "Recording is not a WebM container", 400)
        await repo.admit_segment(current, recording_id, manifest, signature)
        await writer.put(manifest.object_key, encrypted)
        try:
            await repo.commit_segment(current, recording_id, manifest, signature)
        except BaseException:
            await writer.delete(manifest.object_key)
            raise
        job.uploaded = True
        return Response(status_code=204)

    @app.websocket("/jobs/{recording_id}/rtc")
    async def signaling(browser: WebSocket, recording_id: UUID) -> None:
        job = jobs.get(recording_id)
        cookie = browser.cookies.get("np_recorder", "")
        if (
            job is None
            or job.connected
            or browser.headers.get("origin") != origin
            or not hmac.compare_digest(cookie.encode(), job.cookie.encode())
        ):
            await browser.close(code=1008)
            return
        try:
            current = await identity.session(job.current.session_id)
            await repo.worker(current, recording_id)
            query = parameters(list(browser.query_params.multi_items()))
            async with repo.access.transaction(current) as tx:
                room, token = await rooms.issue(
                    tx, current, job.recording.attempt_id, recording_id, job.recording.deadline
                )
            await asyncio.to_thread(leases.admit, recording_id, room, job.recording.deadline)
        except (ApiError, ValueError, OSError):
            await browser.close(code=1008, reason="Recording authority is unavailable")
            return
        job.connected = True
        target = sfu_origin.replace("https://", "wss://", 1).replace("http://", "ws://", 1)
        try:
            async with connect(
                target.rstrip("/") + "/rtc?" + query,
                additional_headers={"Authorization": "Bearer " + token.get_secret_value()},
                max_size=SIGNAL_LIMIT,
                max_queue=4,
                write_limit=SIGNAL_LIMIT,
                open_timeout=5,
                close_timeout=2,
                proxy=None,
                logger=quiet,
            ) as upstream:
                await browser.accept()

                async def send() -> None:
                    while True:
                        message = await browser.receive()
                        if message["type"] == "websocket.disconnect":
                            return
                        data = (
                            message.get("bytes")
                            if message.get("bytes") is not None
                            else message.get("text")
                        )
                        if not isinstance(data, (bytes, str)) or len(data) > SIGNAL_LIMIT:
                            raise ApiError(
                                "MEDIA_SIGNAL_INVALID", "Invalid recorder signaling", 400
                            )
                        await upstream.send(sanitize_request(data))

                async def receive() -> None:
                    async for data in upstream:
                        if isinstance(data, str):
                            await browser.send_text(sanitize_response(data, room, recording_id))
                        else:
                            await browser.send_bytes(
                                sanitize_binary_response(data, room, recording_id)
                            )

                async def watch() -> None:
                    while True:
                        await asyncio.sleep(1)
                        await asyncio.to_thread(leases.ready)
                        await repo.worker(
                            await identity.session(job.current.session_id), recording_id
                        )

                tasks = [asyncio.create_task(fn()) for fn in (send, receive, watch)]
                try:
                    done, _ = await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
                    for task in done:
                        task.result()
                finally:
                    for task in tasks:
                        task.cancel()
                    await asyncio.gather(*tasks, return_exceptions=True)
        except (ApiError, WebSocketDisconnect, WebSocketException, OSError, ValueError):
            logging.getLogger("neuroproctor.evidence").info("recording_connection_ended")
        finally:
            await asyncio.to_thread(leases.request, recording_id)
            await control.remove(room, recording_id)
            await asyncio.to_thread(leases.acknowledged, recording_id)
            if browser.application_state.value != 2 and browser.client_state.value != 2:
                await browser.close(code=1000)

    @app.get("/media/evidence/{grant_id}")
    async def replay(grant_id: UUID, request: Request) -> Response:
        current = await identity.session(request.cookies.get("np_session"))
        manifest, signature = await repo.replay_asset(current, grant_id)
        try:
            encrypted = await reader.get(manifest.object_key)
            payload = repo.sealer.open(
                encrypted,
                manifest,
                signature,
                institution_id=manifest.institution_id,
                recording_id=manifest.recording_id,
            )
        except EvidenceIntegrityError:
            raise ApiError(
                "EVIDENCE_INTEGRITY_FAILED", "Recording evidence failed integrity verification", 409
            ) from None
        # Reject revocation/expiry that happened while storage was being read.
        await repo.replay_asset(await identity.session(current.session_id), grant_id)
        headers = {
            "Cache-Control": "private, no-store",
            "X-Content-Type-Options": "nosniff",
            "Accept-Ranges": "bytes",
            "Content-Disposition": f'inline; filename="{grant_id}.webm"',
        }
        range_value = request.headers.get("range")
        status = 200
        if range_value:
            try:
                if not range_value.startswith("bytes=") or "," in range_value:
                    raise ValueError("invalid range")
                start_value, end_value = range_value[6:].split("-")
                start_at, end_at = (
                    int(start_value),
                    int(end_value) if end_value else len(payload) - 1,
                )
                if not 0 <= start_at <= end_at < len(payload):
                    raise ValueError("invalid range")
            except ValueError:
                return Response(
                    status_code=416, headers={"Content-Range": f"bytes */{len(payload)}", **headers}
                )
            headers["Content-Range"] = f"bytes {start_at}-{end_at}/{len(payload)}"
            payload, status = payload[start_at : end_at + 1], 206
        return Response(
            payload, status_code=status, media_type=manifest.media_type, headers=headers
        )

    return app
