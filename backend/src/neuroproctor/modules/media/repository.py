from __future__ import annotations

import hashlib
import hmac
from datetime import UTC, datetime, timedelta
from typing import cast
from uuid import UUID

from pydantic import SecretStr
from sqlalchemy import func, select

from neuroproctor.common.errors import ApiError
from neuroproctor.modules.attempts.media_access import (
    AttemptMediaAccess,
    MediaEligibility,
    MediaPurpose,
)
from neuroproctor.modules.authorization.repository import (
    AuthorizationRepository,
    AuthorizationTransaction,
)
from neuroproctor.modules.identity.models import UserSession
from neuroproctor.modules.media.camera_access import CameraScope
from neuroproctor.modules.media.contracts import MediaGrant, MediaGrantRequest
from neuroproctor.modules.media.models import GrantRow, RoomRow
from neuroproctor.modules.media.tokens import LiveKitSigner, sources


def fingerprint(current: UserSession) -> str:
    return hashlib.sha256(current.session_id.encode()).hexdigest()


class SQLMediaRepository:
    def __init__(
        self, access: AuthorizationRepository, attempts: AttemptMediaAccess, signer: LiveKitSigner
    ):
        self.access, self.attempts, self.signer = access, attempts, signer

    async def camera_scope(self, current: UserSession, viewer_grant_id: UUID) -> CameraScope:
        async with self.access.transaction(current, write=True) as tx:
            return await self.camera_scope_in(tx, current, viewer_grant_id)

    async def camera_viewer(self, current: UserSession, attempt_id: UUID) -> UUID:
        """Select only this authenticated actor/session's current viewer grant."""
        async with self.access.transaction(current, write=True) as tx:
            viewer_id = await tx.session.scalar(
                select(GrantRow.id)
                .where(
                    GrantRow.institution_id == tx.principal.institution_id,
                    GrantRow.attempt_id == attempt_id,
                    GrantRow.actor_id == tx.principal.id,
                    GrantRow.session_fingerprint == fingerprint(current),
                    GrantRow.purpose == "invigilator",
                    GrantRow.status == "ISSUED",
                    GrantRow.expires_at > datetime.now(UTC),
                )
                .order_by(GrantRow.created_at.desc(), GrantRow.id.desc())
                .limit(1)
            )
            if viewer_id is None:
                raise ApiError("CAMERA_SCOPE_DENIED", "Current viewer authority required", 403)
            await self.camera_scope_in(tx, current, viewer_id)
            return viewer_id

    async def camera_scope_in(
        self, tx: AuthorizationTransaction, current: UserSession, viewer_grant_id: UUID
    ) -> CameraScope:
        """Recheck real staff authority and the student's current publishing lease.

        No caller-supplied tenant, room, publisher identity or track is trusted.
        Locks also serialize grant revocation with a protected observation commit.
        """
        viewer = await tx.session.scalar(
            select(GrantRow).where(
                GrantRow.institution_id == tx.principal.institution_id,
                GrantRow.id == viewer_grant_id,
            )
        )
        if viewer is None:
            raise ApiError("RESOURCE_NOT_FOUND", "Media scope is unavailable", 404)
        eligible = await self.eligibility(tx, current, viewer)
        # The owning caller holds the tenant's authorization write lock. Refresh
        # the grant under a row lock before deciding current publication scope.
        await tx.session.refresh(viewer, with_for_update=True)
        at = datetime.now(UTC)
        if viewer.purpose != "invigilator" or viewer.status != "ISSUED" or viewer.expires_at <= at:
            raise ApiError("CAMERA_SCOPE_DENIED", "Current invigilator media grant required", 403)
        if not eligible.camera:
            raise ApiError("CAMERA_SCOPE_DENIED", "Camera collection is not authorized", 403)
        publishers = (
            await tx.session.scalars(
                select(GrantRow)
                .where(
                    GrantRow.institution_id == eligible.institution_id,
                    GrantRow.attempt_id == viewer.attempt_id,
                    GrantRow.room_id == viewer.room_id,
                    GrantRow.actor_id == eligible.student_id,
                    GrantRow.purpose == "student",
                    GrantRow.status == "ISSUED",
                    GrantRow.expires_at > at,
                    GrantRow.lease_generation == eligible.lease_generation,
                    GrantRow.policy_version == eligible.policy_version,
                )
                .limit(2)
                .with_for_update()
            )
        ).all()
        if len(publishers) != 1:
            raise ApiError("CAMERA_SCOPE_DENIED", "One current student publisher is required", 409)
        publisher = publishers[0]
        return CameraScope(
            eligible.institution_id,
            viewer.attempt_id,
            viewer.room_id,
            viewer.id,
            publisher.id,
            eligible.lease_generation,
            eligible.policy_version,
            min(viewer.expires_at, publisher.expires_at, eligible.deadline),
        )

    async def eligibility(
        self, tx: AuthorizationTransaction, current: UserSession, row: GrantRow
    ) -> MediaEligibility:
        if row.actor_id != tx.principal.id or not hmac.compare_digest(
            row.session_fingerprint, fingerprint(current)
        ):
            raise ApiError("AUTHORIZATION_DENIED", "Access is not permitted", 403)
        result = await self.attempts.authorize(
            tx,
            current,
            row.attempt_id,
            cast(MediaPurpose, row.purpose),
            row.device_id,
            row.lease_generation if row.purpose == "student" else None,
        )
        if (
            result.lease_generation != row.lease_generation
            or result.policy_version != row.policy_version
        ):
            raise ApiError("MEDIA_GRANT_STALE", "Media eligibility has changed", 409)
        return result

    async def audit(
        self,
        tx: AuthorizationTransaction,
        row: GrantRow,
        eligible: MediaEligibility,
        action: str,
        request_id: UUID,
    ) -> None:
        await tx.record_attempt_audit(
            action,
            row.attempt_id,
            eligible.exam_id,
            eligible.student_id,
            request_id,
            staff=row.purpose == "invigilator",
        )

    def dto(self, row: GrantRow, eligible: MediaEligibility) -> MediaGrant:
        status = (
            "REVOKED"
            if row.status == "REVOKED"
            else ("EXPIRED" if datetime.now(UTC) >= row.expires_at else "ISSUED")
        )
        return MediaGrant(
            id=row.id,
            attempt_id=row.attempt_id,
            purpose=cast(MediaPurpose, row.purpose),
            expires_at=row.expires_at,
            status=status,
            signaling_path=f"/api/v1/media/grants/{row.id}/rtc",
            can_publish=row.purpose == "student",
            can_subscribe=row.purpose == "invigilator",
            allowed_sources=sources(eligible) if row.purpose == "student" else [],
        )

    async def issue(
        self, current: UserSession, attempt_id: UUID, body: MediaGrantRequest, request_id: UUID
    ) -> MediaGrant:
        async with self.access.transaction(current, write=True) as tx:
            eligible = await self.attempts.authorize(
                tx,
                current,
                attempt_id,
                body.purpose,
                body.device_id,
                body.lease_generation,
            )
            encoded = str(attempt_id) + "\0" + body.model_dump_json()
            payload_hash = hashlib.sha256(encoded.encode()).hexdigest()
            existing = await tx.session.scalar(
                select(GrantRow).where(
                    GrantRow.institution_id == tx.principal.institution_id,
                    GrantRow.actor_id == tx.principal.id,
                    GrantRow.command_id == body.command_id,
                )
            )
            if existing is not None:
                await self.eligibility(tx, current, existing)
                if not hmac.compare_digest(existing.payload_hash, payload_hash):
                    raise ApiError(
                        "IDEMPOTENCY_CONFLICT", "Command was used with different input", 409
                    )
                await self.audit(tx, existing, eligible, "media.read", request_id)
                return self.dto(existing, eligible)
            at = datetime.now(UTC)
            active = await tx.session.scalar(
                select(GrantRow.id).where(
                    GrantRow.institution_id == eligible.institution_id,
                    GrantRow.attempt_id == attempt_id,
                    GrantRow.actor_id == eligible.actor_id,
                    GrantRow.status == "ISSUED",
                    GrantRow.expires_at > at,
                )
            )
            if active is not None:
                raise ApiError(
                    "MEDIA_GRANT_EXISTS", "Release or wait for the current media grant", 409
                )
            count = await tx.session.scalar(
                select(func.count())
                .select_from(GrantRow)
                .where(
                    GrantRow.institution_id == eligible.institution_id,
                    GrantRow.attempt_id == attempt_id,
                )
            )
            if (count or 0) >= 20000:
                raise ApiError(
                    "RESOURCE_LIMIT", "Media grant quota reached; request supervision", 409
                )
            room = await tx.session.scalar(
                select(RoomRow).where(
                    RoomRow.institution_id == eligible.institution_id,
                    RoomRow.attempt_id == attempt_id,
                )
            )
            if room is None:
                room = RoomRow(institution_id=eligible.institution_id, attempt_id=attempt_id)
                tx.session.add(room)
                await tx.session.flush()
            expires_at = min(
                at + timedelta(seconds=30),
                eligible.deadline,
                datetime.fromtimestamp(current.expires_at, UTC),
            )
            if expires_at <= at + timedelta(seconds=1):
                raise ApiError("MEDIA_WINDOW_CLOSED", "Media grant window has ended", 409)
            row = GrantRow(
                institution_id=eligible.institution_id,
                attempt_id=attempt_id,
                room_id=room.id,
                actor_id=eligible.actor_id,
                purpose=body.purpose,
                command_id=body.command_id,
                payload_hash=payload_hash,
                session_fingerprint=fingerprint(current),
                device_id=body.device_id,
                lease_generation=eligible.lease_generation,
                policy_version=eligible.policy_version,
                created_at=at,
                expires_at=expires_at,
            )
            tx.session.add(row)
            await tx.session.flush()
            await self.audit(tx, row, eligible, "media.issued", request_id)
            return self.dto(row, eligible)

    async def row(self, tx: AuthorizationTransaction, grant_id: UUID) -> GrantRow:
        row = await tx.session.scalar(
            select(GrantRow).where(
                GrantRow.institution_id == tx.principal.institution_id,
                GrantRow.id == grant_id,
            )
        )
        if row is None:
            raise ApiError("RESOURCE_NOT_FOUND", "Resource is not available", 404)
        return row

    async def read(self, current: UserSession, grant_id: UUID, request_id: UUID) -> MediaGrant:
        async with self.access.transaction(current) as tx:
            row = await self.row(tx, grant_id)
            eligible = await self.eligibility(tx, current, row)
            await self.audit(tx, row, eligible, "media.read", request_id)
            return self.dto(row, eligible)

    async def connect(
        self, current: UserSession, grant_id: UUID, request_id: UUID | None = None
    ) -> tuple[UUID, SecretStr, datetime]:
        async with self.access.transaction(current, write=request_id is not None) as tx:
            row = await self.row(tx, grant_id)
            eligible = await self.eligibility(tx, current, row)
            if row.status != "ISSUED" or datetime.now(UTC) >= row.expires_at:
                raise ApiError("MEDIA_GRANT_EXPIRED", "Media grant is no longer active", 403)
            if request_id is not None:
                await self.audit(tx, row, eligible, "media.joined", request_id)
            return (
                row.room_id,
                self.signer.participant(
                    eligible,
                    cast(MediaPurpose, row.purpose),
                    row.room_id,
                    row.id,
                    row.expires_at,
                ),
                row.expires_at,
            )

    async def revoke(self, current: UserSession, grant_id: UUID, request_id: UUID) -> UUID:
        async with self.access.transaction(current, write=True) as tx:
            row = await self.row(tx, grant_id)
            # Current owner/session/eligibility required. Independent guard also
            # removes expired/stale participants when this route is no longer allowed.
            if row.actor_id != tx.principal.id or not hmac.compare_digest(
                row.session_fingerprint, fingerprint(current)
            ):
                raise ApiError("AUTHORIZATION_DENIED", "Access is not permitted", 403)
            if row.status == "ISSUED":
                eligible = await self.attempts.authorize(
                    tx,
                    current,
                    row.attempt_id,
                    cast(MediaPurpose, row.purpose),
                    row.device_id,
                    row.lease_generation if row.purpose == "student" else None,
                )
                row.status = "REVOKED"
                await self.audit(tx, row, eligible, "media.revoked", request_id)
            return row.room_id
