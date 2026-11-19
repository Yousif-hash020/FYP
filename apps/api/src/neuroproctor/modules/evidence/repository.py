"""Recording metadata only. Media bytes belong to the private data plane."""

import hashlib
import hmac
from datetime import UTC, datetime, timedelta
from typing import Literal, cast
from uuid import UUID, uuid4

from sqlalchemy import func, select

from neuroproctor.common.errors import ApiError
from neuroproctor.modules.attempts.evidence_access import AttemptEvidenceAccess, RecordingSource
from neuroproctor.modules.authorization.evidence_audit import record_evidence_audit
from neuroproctor.modules.authorization.repository import (
    AuthorizationRepository,
    AuthorizationTransaction,
)
from neuroproctor.modules.evidence.models import (
    EvidenceSegment,
    ReceiptRow,
    Recording,
    RecordingCommand,
    RecordingCreate,
    RecordingHold,
    RecordingNotice,
    RecordingRow,
    RecordingState,
    ReplayGrant,
    ReplayRow,
    SegmentRow,
    now,
)
from neuroproctor.modules.evidence.sealing import (
    EvidenceIntegrityError,
    EvidenceSealer,
    SegmentManifest,
)
from neuroproctor.modules.identity.models import UserSession


class RecordingRepository:
    async def camera_observation_in(
        self,
        tx: AuthorizationTransaction,
        current: UserSession,
        recording_id: UUID,
        attempt_id: UUID,
    ) -> datetime:
        """Owning recording admission for the private camera observation writer."""
        row = await tx.session.scalar(
            select(RecordingRow)
            .where(
                RecordingRow.institution_id == tx.principal.institution_id,
                RecordingRow.id == recording_id,
            )
            .with_for_update()
        )
        if (
            row is None
            or row.attempt_id != attempt_id
            or row.source != "camera"
            or row.actor_id != tx.principal.id
            or row.state not in {"REQUESTED", "RECORDING"}
            or now() >= row.deadline
        ):
            raise ApiError("CAMERA_RECORDING_DENIED", "Current camera recording required", 403)
        eligible = await self.attempts.record(tx, current, attempt_id, "camera")
        if eligible.policy_version != row.policy_version:
            raise ApiError("POLICY_CHANGED", "Recording policy has changed", 409)
        return row.deadline

    async def student_status(self, current: UserSession, attempt_id: UUID) -> list[RecordingNotice]:
        async with self.access.transaction(current) as tx:
            await self.attempts.student_status(tx, current, attempt_id)
            rows = await tx.session.scalars(
                select(RecordingRow)
                .where(
                    RecordingRow.institution_id == tx.principal.institution_id,
                    RecordingRow.attempt_id == attempt_id,
                    RecordingRow.source.in_(["camera", "screen_share"]),
                    RecordingRow.state.in_(["REQUESTED", "RECORDING"]),
                    RecordingRow.deadline > now(),
                )
                .limit(3)
            )
            return [
                RecordingNotice(
                    source=cast(RecordingSource, row.source),
                    state=cast(RecordingState, row.state),
                    deadline=row.deadline,
                )
                for row in rows
            ]

    def __init__(
        self,
        access: AuthorizationRepository,
        attempts: AttemptEvidenceAccess,
        sealer: EvidenceSealer,
    ):
        self.access, self.attempts, self.sealer = access, attempts, sealer

    async def row(self, tx: AuthorizationTransaction, recording_id: UUID) -> RecordingRow:
        row = await tx.session.scalar(
            select(RecordingRow).where(
                RecordingRow.institution_id == tx.principal.institution_id,
                RecordingRow.id == recording_id,
            )
        )
        if row is None:
            raise ApiError("RESOURCE_NOT_FOUND", "Recording is unavailable", 404)
        return row

    async def dto(self, tx: AuthorizationTransaction, row: RecordingRow) -> Recording:
        count = await tx.session.scalar(
            select(func.count())
            .select_from(SegmentRow)
            .where(
                SegmentRow.institution_id == row.institution_id,
                SegmentRow.recording_id == row.id,
            )
        )
        return Recording(
            id=row.id,
            attempt_id=row.attempt_id,
            exam_id=row.exam_id,
            source=cast(Literal["camera", "screen_share", "retired"], row.source)
            if row.source in {"camera", "screen_share"}
            else "retired",
            state=cast(RecordingState, row.state),
            revision=row.revision,
            policy_version=row.policy_version,
            created_at=row.created_at,
            started_at=row.started_at,
            ended_at=row.ended_at,
            deadline=row.deadline,
            retention_until=row.retention_until,
            legal_hold=row.legal_hold,
            duration_seconds=row.duration_seconds,
            error_code=row.error_code,
            segment_count=count or 0,
        )

    async def audit(
        self, tx: AuthorizationTransaction, row: RecordingRow, action: str, request_id: UUID
    ) -> None:
        await record_evidence_audit(tx, action, row.id, row.attempt_id, row.exam_id, request_id)

    async def create(
        self, current: UserSession, attempt_id: UUID, body: RecordingCreate, request_id: UUID
    ) -> Recording:
        async with self.access.transaction(current, write=True) as tx:
            eligible = await self.attempts.record(tx, current, attempt_id, body.source)
            if body.policy_version != eligible.policy_version:
                raise ApiError("POLICY_CHANGED", "Acknowledge the current recording policy", 409)
            encoded = str(attempt_id) + "\0" + body.model_dump_json()
            digest = hashlib.sha256(encoded.encode()).hexdigest()
            old = await tx.session.scalar(
                select(RecordingRow).where(
                    RecordingRow.institution_id == tx.principal.institution_id,
                    RecordingRow.actor_id == tx.principal.id,
                    RecordingRow.command_id == body.command_id,
                )
            )
            if old is not None:
                if not hmac.compare_digest(old.payload_hash, digest):
                    raise ApiError(
                        "IDEMPOTENCY_CONFLICT", "Command was used with different input", 409
                    )
                await self.audit(tx, old, "evidence.metadata", request_id)
                return await self.dto(tx, old)
            abandoned = await tx.session.scalars(
                select(RecordingRow)
                .where(
                    RecordingRow.institution_id == eligible.institution_id,
                    RecordingRow.attempt_id == attempt_id,
                    RecordingRow.source == body.source,
                    RecordingRow.state.in_(["REQUESTED", "RECORDING"]),
                    RecordingRow.deadline < now() - timedelta(seconds=10),
                )
                .limit(10)
            )
            for pending in abandoned:
                pending.state = (
                    "PARTIAL" if (await self.dto(tx, pending)).segment_count else "FAILED"
                )
                pending.ended_at, pending.owner_session = now(), b""
                pending.error_code = "WORKER_DEADLINE_EXPIRED"
                pending.revision += 1
            await tx.session.flush()
            active = await tx.session.scalar(
                select(RecordingRow.id).where(
                    RecordingRow.institution_id == eligible.institution_id,
                    RecordingRow.attempt_id == attempt_id,
                    RecordingRow.source == body.source,
                    RecordingRow.state.in_(["REQUESTED", "RECORDING"]),
                )
            )
            if active is not None:
                raise ApiError(
                    "RECORDING_EXISTS",
                    "A recording of this source is already pending or active",
                    409,
                )
            total = await tx.session.scalar(
                select(func.count())
                .select_from(RecordingRow)
                .where(
                    RecordingRow.institution_id == eligible.institution_id,
                    RecordingRow.attempt_id == attempt_id,
                )
            )
            if (total or 0) >= 10:
                raise ApiError("RESOURCE_LIMIT", "Recording quota reached", 409)
            at, identifier = now(), uuid4()
            deadline = min(
                at + timedelta(seconds=body.duration_seconds),
                eligible.deadline,
                datetime.fromtimestamp(current.expires_at, UTC),
            )
            if (deadline - at).total_seconds() < 2:
                raise ApiError("RECORDING_WINDOW_CLOSED", "Recording window has ended", 409)
            row = RecordingRow(
                id=identifier,
                institution_id=eligible.institution_id,
                attempt_id=attempt_id,
                exam_id=eligible.exam_id,
                student_id=eligible.student_id,
                actor_id=tx.principal.id,
                command_id=body.command_id,
                payload_hash=digest,
                owner_session=self.sealer.wrap_session(
                    current.session_id, eligible.institution_id, identifier
                ),
                source=body.source,
                policy_version=body.policy_version,
                duration_seconds=body.duration_seconds,
                deadline=deadline,
                retention_until=eligible.deadline + timedelta(days=eligible.retention_days),
            )
            tx.session.add(row)
            await tx.session.flush()
            await self.audit(tx, row, "evidence.create", request_id)
            return await self.dto(tx, row)

    async def read(self, current: UserSession, recording_id: UUID, request_id: UUID) -> Recording:
        async with self.access.transaction(current, write=True) as tx:
            row = await self.row(tx, recording_id)
            await self.attempts.metadata(tx, row.attempt_id, row.exam_id)
            if row.state in {"REQUESTED", "RECORDING"} and now() > row.deadline + timedelta(
                seconds=10
            ):
                row.state = "PARTIAL" if (await self.dto(tx, row)).segment_count else "FAILED"
                row.ended_at, row.owner_session, row.error_code = (
                    now(),
                    b"",
                    "WORKER_DEADLINE_EXPIRED",
                )
                row.revision += 1
                await tx.session.flush()
            await self.audit(tx, row, "evidence.metadata", request_id)
            return await self.dto(tx, row)

    async def listing(
        self,
        current: UserSession,
        attempt_id: UUID,
        exam_id: UUID,
        offset: int,
        limit: int,
        request_id: UUID,
    ) -> list[Recording]:
        async with self.access.transaction(current) as tx:
            await self.attempts.metadata(tx, attempt_id, exam_id)
            rows = await tx.session.scalars(
                select(RecordingRow)
                .where(
                    RecordingRow.institution_id == tx.principal.institution_id,
                    RecordingRow.attempt_id == attempt_id,
                    RecordingRow.exam_id == exam_id,
                )
                .order_by(RecordingRow.created_at.desc(), RecordingRow.id)
                .offset(offset)
                .limit(limit)
            )
            result = []
            for row in rows:
                await self.audit(tx, row, "evidence.metadata", request_id)
                result.append(await self.dto(tx, row))
            return result

    async def command(
        self,
        current: UserSession,
        recording_id: UUID,
        action: Literal["stop", "hold", "delete"],
        body: RecordingCommand | RecordingHold,
        request_id: UUID,
    ) -> Recording:
        async with self.access.transaction(current, write=True) as tx:
            row = await self.row(tx, recording_id)
            if action == "stop":
                await self.attempts.stop(tx, row.attempt_id, row.exam_id)
            else:
                await self.attempts.manage(tx, row.attempt_id, row.exam_id)
            digest = hashlib.sha256(
                (str(recording_id) + "\0" + action + "\0" + body.model_dump_json()).encode()
            ).hexdigest()
            old = await tx.session.get(
                ReceiptRow, (tx.principal.institution_id, tx.principal.id, body.command_id)
            )
            if old is not None:
                if old.recording_id != row.id or not hmac.compare_digest(old.payload_hash, digest):
                    raise ApiError(
                        "IDEMPOTENCY_CONFLICT", "Command was used with different input", 409
                    )
                await self.audit(tx, row, "evidence.metadata", request_id)
                return await self.dto(tx, row)
            if body.expected_revision != row.revision:
                raise ApiError("RECORDING_REVISION_CONFLICT", "Refresh the current recording", 409)
            if action == "stop":
                if row.state in {"REQUESTED", "RECORDING"}:
                    count = (await self.dto(tx, row)).segment_count
                    row.state, row.ended_at, row.owner_session = (
                        "PARTIAL" if count else "FAILED",
                        now(),
                        b"",
                    )
                    row.error_code = "STOPPED_BY_AUTHORIZED_STAFF"
            elif action == "hold":
                if not isinstance(body, RecordingHold) or row.state in {"DELETING", "DELETED"}:
                    raise ApiError(
                        "RECORDING_STATE_CONFLICT", "Hold cannot change during deletion", 409
                    )
                row.legal_hold = body.held
            else:
                if row.legal_hold or now() < row.retention_until:
                    raise ApiError(
                        "EVIDENCE_RETAINED", "Retention or legal hold prevents deletion", 409
                    )
                if row.state not in {"COMPLETE", "PARTIAL", "FAILED"}:
                    raise ApiError(
                        "RECORDING_STATE_CONFLICT", "Stop recording before deletion", 409
                    )
                row.state = "DELETING"
            row.revision += 1
            tx.session.add(
                ReceiptRow(
                    institution_id=tx.principal.institution_id,
                    actor_id=tx.principal.id,
                    command_id=body.command_id,
                    recording_id=row.id,
                    payload_hash=digest,
                )
            )
            await tx.session.flush()
            await self.audit(tx, row, "evidence." + action, request_id)
            return await self.dto(tx, row)

    def playable(self, row: RecordingRow) -> None:
        self.current_source(row)
        if row.state not in {"COMPLETE", "PARTIAL"} or (
            now() >= row.retention_until and not row.legal_hold
        ):
            raise ApiError(
                "EVIDENCE_UNAVAILABLE", "Recording evidence is not available for replay", 409
            )

    def current_source(self, row: RecordingRow) -> None:
        if row.source not in {"camera", "screen_share"}:
            raise ApiError(
                "RECORDING_SOURCE_RETIRED", "This historical source is no longer available", 409
            )

    def manifest(self, row: RecordingRow, segment: SegmentRow) -> SegmentManifest:
        self.current_source(row)
        value = SegmentManifest.model_validate(segment.manifest)
        self.sealer.verify_manifest(value, segment.signature, row.institution_id, row.id)
        if (
            value.segment_id != segment.id
            or value.source != row.source
            or value.media_type != "video/webm"
        ):
            raise EvidenceIntegrityError("Evidence segment binding is invalid")
        return value

    async def segments(
        self, current: UserSession, recording_id: UUID, request_id: UUID
    ) -> list[EvidenceSegment]:
        async with self.access.transaction(current) as tx:
            row = await self.row(tx, recording_id)
            await self.attempts.review(tx, row.attempt_id, row.exam_id)
            self.playable(row)
            rows = await tx.session.scalars(
                select(SegmentRow)
                .where(
                    SegmentRow.institution_id == row.institution_id,
                    SegmentRow.recording_id == row.id,
                )
                .order_by(SegmentRow.created_at, SegmentRow.id)
                .limit(8)
            )
            result = []
            for segment in rows:
                manifest = self.manifest(row, segment)
                result.append(
                    EvidenceSegment(
                        id=segment.id,
                        recording_id=row.id,
                        media_type=manifest.media_type,
                        start_ms=manifest.start_ms,
                        end_ms=manifest.end_ms,
                        captured_at=manifest.captured_at,
                        bytes=manifest.bytes,
                        sha256=manifest.sha256,
                    )
                )
            await self.audit(tx, row, "evidence.read", request_id)
            return result

    async def replay(
        self, current: UserSession, recording_id: UUID, segment_id: UUID, request_id: UUID
    ) -> ReplayGrant:
        async with self.access.transaction(current, write=True) as tx:
            row = await self.row(tx, recording_id)
            await self.attempts.review(tx, row.attempt_id, row.exam_id)
            self.playable(row)
            segment = await tx.session.scalar(
                select(SegmentRow).where(
                    SegmentRow.institution_id == row.institution_id,
                    SegmentRow.recording_id == row.id,
                    SegmentRow.id == segment_id,
                )
            )
            if segment is None:
                raise ApiError("RESOURCE_NOT_FOUND", "Evidence segment is unavailable", 404)
            self.manifest(row, segment)
            at = now()
            count = await tx.session.scalar(
                select(func.count())
                .select_from(ReplayRow)
                .where(
                    ReplayRow.institution_id == row.institution_id,
                    ReplayRow.recording_id == row.id,
                )
            )
            if (count or 0) >= 1000:
                raise ApiError("RESOURCE_LIMIT", "Replay grant quota reached", 409)
            expires = min(
                at + timedelta(seconds=30), datetime.fromtimestamp(current.expires_at, UTC)
            )
            if expires <= at:
                raise ApiError("EVIDENCE_UNAVAILABLE", "Replay authorization has expired", 409)
            grant = ReplayRow(
                institution_id=row.institution_id,
                recording_id=row.id,
                segment_id=segment_id,
                actor_id=tx.principal.id,
                session_fingerprint=hashlib.sha256(current.session_id.encode()).hexdigest(),
                created_at=at,
                expires_at=expires,
            )
            tx.session.add(grant)
            await tx.session.flush()
            await self.audit(tx, row, "evidence.replay", request_id)
            return ReplayGrant(id=grant.id, expires_at=expires, path=f"/media/evidence/{grant.id}")

    async def worker(
        self, current: UserSession, recording_id: UUID, *, claim: bool = False
    ) -> tuple[UUID, Recording]:
        async with self.access.transaction(current, write=claim) as tx:
            row = await self.row(tx, recording_id)
            self.current_source(row)
            if (
                row.actor_id != tx.principal.id
                or row.state not in {"REQUESTED", "RECORDING"}
                or now() >= row.deadline
            ):
                raise ApiError("RECORDING_ENDED", "Recording authority has ended", 409)
            eligible = await self.attempts.record(
                tx, current, row.attempt_id, cast(RecordingSource, row.source)
            )
            if eligible.policy_version != row.policy_version:
                raise ApiError("POLICY_CHANGED", "Recording policy has changed", 409)
            if claim:
                if row.state != "REQUESTED":
                    raise ApiError("RECORDING_EXISTS", "Worker already claimed this recording", 409)
                row.state, row.started_at = "RECORDING", now()
                row.revision += 1
                await tx.session.flush()
                await self.audit(tx, row, "evidence.worker", uuid4())
            return row.institution_id, await self.dto(tx, row)

    async def commit_segment(
        self, current: UserSession, recording_id: UUID, manifest: SegmentManifest, signature: str
    ) -> None:
        async with self.access.transaction(current, write=True) as tx:
            row = await self.segment_access(tx, current, recording_id, manifest, signature)
            tx.session.add(
                SegmentRow(
                    id=manifest.segment_id,
                    institution_id=row.institution_id,
                    recording_id=row.id,
                    manifest=manifest.model_dump(mode="json"),
                    signature=signature,
                )
            )
            await tx.session.flush()
            await self.audit(tx, row, "evidence.worker", uuid4())

    async def segment_access(
        self,
        tx: AuthorizationTransaction,
        current: UserSession,
        recording_id: UUID,
        manifest: SegmentManifest,
        signature: str,
    ) -> RecordingRow:
        row = await self.row(tx, recording_id)
        self.current_source(row)
        if (
            row.actor_id != tx.principal.id
            or row.state != "RECORDING"
            or now() > row.deadline + timedelta(seconds=10)
        ):
            raise ApiError("RECORDING_ENDED", "Recording authority has ended", 409)
        eligible = await self.attempts.record(
            tx, current, row.attempt_id, cast(RecordingSource, row.source)
        )
        self.sealer.verify_manifest(manifest, signature, row.institution_id, row.id)
        if (
            eligible.policy_version != row.policy_version
            or manifest.source != row.source
            or row.started_at is None
            or manifest.captured_at < row.started_at
            or manifest.captured_at + timedelta(milliseconds=manifest.end_ms) > row.deadline
            or manifest.start_ms != 0
            or manifest.end_ms > row.duration_seconds * 1000
            or manifest.media_type != "video/webm"
        ):
            raise ApiError(
                "EVIDENCE_SEGMENT_INVALID",
                "Recording segment is outside its authorized bounds",
                409,
            )
        if (await self.dto(tx, row)).segment_count:
            raise ApiError("RESOURCE_LIMIT", "This bounded recording already has its segment", 409)
        return row

    async def admit_segment(
        self, current: UserSession, recording_id: UUID, manifest: SegmentManifest, signature: str
    ) -> None:
        async with self.access.transaction(current) as tx:
            await self.segment_access(tx, current, recording_id, manifest, signature)

    async def finish(self, current: UserSession, recording_id: UUID, *, failed: bool) -> Recording:
        async with self.access.transaction(current, write=True) as tx:
            row = await self.row(tx, recording_id)
            if row.actor_id != tx.principal.id:
                raise ApiError("AUTHORIZATION_DENIED", "Recording owner is required", 403)
            if row.state in {"REQUESTED", "RECORDING"}:
                count = (await self.dto(tx, row)).segment_count
                row.state = "PARTIAL" if count and failed else "COMPLETE" if count else "FAILED"
                row.error_code = "WORKER_FAILED" if failed else "NO_MEDIA" if not count else None
                row.ended_at, row.owner_session = now(), b""
                row.revision += 1
                await tx.session.flush()
            return await self.dto(tx, row)

    async def replay_asset(
        self, current: UserSession, grant_id: UUID
    ) -> tuple[SegmentManifest, str]:
        async with self.access.transaction(current) as tx:
            grant = await tx.session.get(ReplayRow, grant_id)
            if (
                grant is None
                or grant.institution_id != tx.principal.institution_id
                or grant.actor_id != tx.principal.id
                or now() >= grant.expires_at
                or not hmac.compare_digest(
                    grant.session_fingerprint,
                    hashlib.sha256(current.session_id.encode()).hexdigest(),
                )
            ):
                raise ApiError("EVIDENCE_UNAVAILABLE", "Replay authorization is unavailable", 403)
            row = await self.row(tx, grant.recording_id)
            await self.attempts.review(tx, row.attempt_id, row.exam_id)
            self.playable(row)
            segment = await tx.session.get(SegmentRow, grant.segment_id)
            if (
                segment is None
                or segment.institution_id != row.institution_id
                or segment.recording_id != row.id
            ):
                raise ApiError("EVIDENCE_UNAVAILABLE", "Recording evidence is unavailable", 404)
            manifest = self.manifest(row, segment)
            await self.audit(tx, row, "evidence.read", uuid4())
            return manifest, segment.signature

    async def deletion_assets(self, current: UserSession, recording_id: UUID) -> list[str]:
        async with self.access.transaction(current, write=True) as tx:
            row = await self.row(tx, recording_id)
            await self.attempts.manage(tx, row.attempt_id, row.exam_id)
            if row.state != "DELETING" or row.legal_hold or now() < row.retention_until:
                raise ApiError("EVIDENCE_RETAINED", "Evidence cannot be deleted", 409)
            segments = await tx.session.scalars(
                select(SegmentRow)
                .where(
                    SegmentRow.institution_id == row.institution_id,
                    SegmentRow.recording_id == row.id,
                )
                .limit(8)
            )
            return [self.manifest(row, segment).object_key for segment in segments]

    async def deleted(self, current: UserSession, recording_id: UUID) -> None:
        async with self.access.transaction(current, write=True) as tx:
            row = await self.row(tx, recording_id)
            await self.attempts.manage(tx, row.attempt_id, row.exam_id)
            if row.state != "DELETING" or row.legal_hold:
                raise ApiError("EVIDENCE_RETAINED", "Evidence cannot be deleted", 409)
            row.state, row.owner_session = "DELETED", b""
            row.revision += 1
            await tx.session.flush()
            await self.audit(tx, row, "evidence.delete", uuid4())
