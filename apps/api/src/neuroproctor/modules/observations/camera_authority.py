"""Application-owned camera jobs; private Python boundary, no public grant route.

Retains the real initiating session and rechecks identity, staff/attempt policy,
both media grants and recording authority. Never synthesizes a user principal.
The initial publication policy admits unavailable results only: no installed
detector has yet met independent qualification requirements.
"""

import asyncio
from dataclasses import dataclass, field
from datetime import UTC, datetime
from uuid import UUID, uuid4

from pydantic import SecretStr

from neuroproctor.common.errors import ApiError
from neuroproctor.modules.authorization.repository import AuthorizationTransaction
from neuroproctor.modules.evidence.repository import RecordingRepository
from neuroproctor.modules.identity.models import UserSession
from neuroproctor.modules.identity.service import IdentityService
from neuroproctor.modules.media.camera_access import CameraMediaAuthority, CameraScope
from neuroproctor.modules.media.control import LiveKitControl
from neuroproctor.modules.media.guard import MediaLeaseStore
from neuroproctor.modules.observations.contracts import (
    BatchIngestRequest,
    CreateSessionRequest,
    FrameObservation,
)
from neuroproctor.modules.observations.repository import ObservationRepository


@dataclass(frozen=True)
class CameraJob:
    id: UUID
    scope: CameraScope
    track_id: str
    recording_id: UUID
    observation_session_id: UUID
    expires_at: datetime
    token: SecretStr = field(repr=False)
    owner_session: SecretStr = field(repr=False)


class CameraAuthority:
    def __init__(
        self,
        identity: IdentityService,
        media: CameraMediaAuthority,
        control: LiveKitControl,
        leases: MediaLeaseStore,
        recordings: RecordingRepository,
        observations: ObservationRepository,
    ) -> None:
        self.identity, self.media, self.control = identity, media, control
        self.leases, self.recordings, self.observations = leases, recordings, observations
        self.jobs: dict[UUID, CameraJob] = {}
        self._admission = asyncio.Lock()

    async def issue_for_recording(
        self, session_id: str, attempt_id: UUID, recording_id: UUID
    ) -> CameraJob:
        current = await self.identity.session(session_id)
        viewer_id = await self.media.camera_viewer(current, attempt_id)
        # issue() independently rechecks authority after the selection transaction.
        return await self.issue(session_id, viewer_id, recording_id)

    async def issue(self, session_id: str, viewer_grant_id: UUID, recording_id: UUID) -> CameraJob:
        async with self._admission:
            if len(self.jobs) >= 2 or any(
                j.recording_id == recording_id for j in self.jobs.values()
            ):
                raise ApiError("CAMERA_WORKER_CAPACITY", "Camera worker is at capacity", 409)
            current = await self.identity.session(session_id)
            async with self.media.access.transaction(current, write=True) as tx:
                scope = await self.media.camera_scope_in(tx, current, viewer_grant_id)
                deadline = await self.recordings.camera_observation_in(
                    tx, current, recording_id, scope.attempt_id
                )
            expires_at = min(scope.expires_at, deadline)
            await asyncio.to_thread(
                self.leases.require_active, scope.publisher_grant_id, scope.room_id
            )
            track_id = await self.control.camera_track(scope.room_id, scope.publisher_grant_id)
            job_id = uuid4()
            token = self.media.signer.camera_worker(scope.room_id, job_id, expires_at)
            # JWT expiry does not evict an existing RTC connection. The independent
            # media guard owns a durable removal entry, even if this process dies.
            await asyncio.to_thread(self.leases.admit, job_id, scope.room_id, expires_at)
            try:
                session = await self.observations.create_session(
                    current,
                    scope.attempt_id,
                    CreateSessionRequest(recording_id=recording_id, source="camera"),
                    worker_id=job_id,
                )
                job = CameraJob(
                    job_id,
                    scope,
                    track_id,
                    recording_id,
                    session.id,
                    expires_at,
                    token,
                    SecretStr(session_id),
                )
                self.jobs[job_id] = job
                return job
            except BaseException:
                await asyncio.to_thread(self.leases.request, job_id)
                raise

    async def _current(self, job: CameraJob) -> UserSession:
        if self.jobs.get(job.id) is not job or datetime.now(UTC) >= job.expires_at:
            raise ApiError("CAMERA_WORKER_EXPIRED", "Camera worker authority has ended", 403)
        await asyncio.to_thread(self.leases.require_active, job.id, job.scope.room_id)
        await asyncio.to_thread(
            self.leases.require_active, job.scope.publisher_grant_id, job.scope.room_id
        )
        return await self.identity.session(job.owner_session.get_secret_value())

    async def _guard(
        self, job: CameraJob, current: UserSession, tx: AuthorizationTransaction
    ) -> None:
        if self.jobs.get(job.id) is not job or datetime.now(UTC) >= job.expires_at:
            raise ApiError("CAMERA_WORKER_EXPIRED", "Camera worker authority has ended", 403)
        scope = await self.media.camera_scope_in(tx, current, job.scope.viewer_grant_id)
        if scope != job.scope or tx.principal.institution_id != job.scope.institution_id:
            raise ApiError("CAMERA_WORKER_STALE", "Camera worker scope has changed", 403)
        await self.recordings.camera_observation_in(
            tx, current, job.recording_id, job.scope.attempt_id
        )
        await asyncio.to_thread(
            self.leases.require_active, job.scope.publisher_grant_id, job.scope.room_id
        )

    async def authorize(self, job: CameraJob) -> bool:
        try:
            current = await self._current(job)
            async with self.media.access.transaction(current, write=True) as tx:
                await self._guard(job, current, tx)
            return True
        except ApiError:
            return False

    async def publish(self, job: CameraJob, frame: FrameObservation) -> None:
        # Protected origin proves which application writer sent metadata, not
        # detector quality or camera authenticity. No unqualified positive claim.
        if (
            frame.status != "NOT_ANALYZED"
            or frame.persons
            or frame.objects
            or frame.pose is not None
            or frame.person_count != 0
            or frame.model_revision is not None
            or frame.capability_models
            or any(status != "NOT_ANALYZED" for status in frame.capabilities.values())
        ):
            raise ApiError("MODEL_NOT_QUALIFIED", "No qualified camera detector configured", 503)
        current = await self._current(job)

        async def guard(tx: AuthorizationTransaction) -> None:
            await self._guard(job, current, tx)

        await self.observations.ingest_frames(
            current,
            job.scope.attempt_id,
            BatchIngestRequest(session_id=job.observation_session_id, frames=(frame,)),
            worker_id=job.id,
            worker_guard=guard,
        )

    async def release(self, job: CameraJob) -> None:
        if self.jobs.get(job.id) is not job:
            return
        # Revoke in-memory authority before awaiting network cleanup.
        self.jobs.pop(job.id, None)
        await asyncio.to_thread(self.leases.request, job.id)
        await self.control.remove(job.scope.room_id, job.id)
        await asyncio.to_thread(self.leases.acknowledged, job.id)

    async def close(self) -> None:
        await asyncio.gather(*(self.release(job) for job in tuple(self.jobs.values())))
