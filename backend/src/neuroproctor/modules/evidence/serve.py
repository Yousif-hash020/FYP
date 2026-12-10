"""Explicit private local worker entrypoint; shares the operator's Redis sessions."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path
from typing import cast
from urllib.parse import urlsplit

import uvicorn
from fastapi import FastAPI
from pydantic import SecretStr

from neuroproctor.common.config import Settings
from neuroproctor.main import create_app
from neuroproctor.modules.attempts.media_access import SQLAttemptMediaAccess
from neuroproctor.modules.directory.eligibility import SQLDirectoryEligibility
from neuroproctor.modules.evidence.repository import RecordingRepository
from neuroproctor.modules.evidence.storage import PrivateObjectStore
from neuroproctor.modules.evidence.worker import create_worker_app
from neuroproctor.modules.exams.attempt_access import SQLAttemptExamAccess
from neuroproctor.modules.identity.service import IdentityService
from neuroproctor.modules.media.control import LiveKitControl
from neuroproctor.modules.media.recording_access import SQLRecordingRoomAccess
from neuroproctor.modules.media.signaling import SignalingGateway
from neuroproctor.modules.media.tokens import LiveKitSigner


class WorkerSettings(Settings):
    evidence_s3_endpoint: str
    evidence_s3_bucket: str
    evidence_writer_key: str
    evidence_writer_secret: SecretStr
    evidence_reader_key: str
    evidence_reader_secret: SecretStr
    evidence_public_origin: str = "http://127.0.0.1:8030"


def build_worker() -> FastAPI:
    settings = WorkerSettings()
    # A new in-memory identity store cannot authenticate sessions issued by a
    # separate API. Tests inject a shared synthetic service into the app factory.
    if not settings.recording_enabled or settings.environment == "test":
        raise ValueError("Explicit development recording with shared Redis sessions is required")
    target = urlsplit(settings.evidence_public_origin)
    if (
        target.scheme not in {"http", "https"}
        or not target.hostname
        or target.username
        or target.password
        or target.path not in {"", "/"}
        or target.query
        or target.fragment
    ):
        raise ValueError("Private worker browser origin is invalid")
    if settings.environment in {"staging", "production"}:
        raise ValueError("Deployed recording worker rollout is not yet verified")
    core = create_app(settings)
    if any(
        value is None
        for value in (
            core.state.evidence_repository,
            core.state.identity_service,
            core.state.media_gateway,
        )
    ):
        raise ValueError("Private worker dependencies are not configured")
    root = Path(__file__).resolve().parents[5]
    static, runner = root / "frontend/dist-recording", root / "frontend/build/recording-runner.mjs"
    if not (static / "recording.js").is_file() or not runner.is_file():
        raise ValueError("Build the pinned private recording browser before starting its worker")
    writer = PrivateObjectStore(
        settings.evidence_s3_endpoint,
        settings.evidence_s3_bucket,
        settings.evidence_writer_key,
        settings.evidence_writer_secret,
        development=True,
    )
    reader = PrivateObjectStore(
        settings.evidence_s3_endpoint,
        settings.evidence_s3_bucket,
        settings.evidence_reader_key,
        settings.evidence_reader_secret,
        development=True,
    )
    signer = LiveKitSigner(
        cast(str, settings.livekit_api_key), cast(SecretStr, settings.livekit_api_secret)
    )
    gateway = cast(SignalingGateway, core.state.media_gateway)
    app = create_worker_app(
        cast(RecordingRepository, core.state.evidence_repository),
        cast(IdentityService, core.state.identity_service),
        SQLRecordingRoomAccess(
            SQLAttemptMediaAccess(SQLAttemptExamAccess(), SQLDirectoryEligibility()), signer
        ),
        cast(LiveKitControl, core.state.media_control),
        gateway.leases,
        writer,
        reader,
        cast(SecretStr, settings.evidence_worker_secret),
        static,
        runner,
        settings.evidence_public_origin.rstrip("/"),
        cast(str, settings.livekit_url),
    )
    private_lifespan = app.router.lifespan_context

    @asynccontextmanager
    async def lifespan(application: FastAPI) -> AsyncIterator[None]:
        async with core.router.lifespan_context(core), private_lifespan(application):
            try:
                yield
            finally:
                await reader.close()
                await writer.close()

    app.router.lifespan_context = lifespan
    return app


if __name__ == "__main__":
    uvicorn.run(build_worker(), host="127.0.0.1", port=8030, access_log=False, log_level="warning")
