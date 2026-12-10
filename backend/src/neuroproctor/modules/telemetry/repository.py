"""Telemetry repository with multi-tenant transactions and forced RLS."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime, timedelta
from typing import Any

from sqlalchemy import delete, desc, select

from neuroproctor.common.errors import ApiError
from neuroproctor.modules.authorization.repository import (
    AuthorizationRepository,
    AuthorizationTransaction,
)
from neuroproctor.modules.identity.models import UserSession
from neuroproctor.modules.telemetry.engine import TelemetryEngine
from neuroproctor.modules.telemetry.models import (
    AlarmRecord,
    DeepHealthReport,
    IdempotencyRecord,
    IdempotencyRecordRow,
    SnapshotType,
    TelemetryReport,
    TelemetrySnapshotRow,
)


class TelemetryRepository:
    (
        """Multi-tenant persistence and orchestration """
        """repository for telemetry, health, and idempotency."""
    )

    def __init__(self, access: AuthorizationRepository, engine: TelemetryEngine) -> None:
        self.access = access
        self.engine = engine

    def _is_university_admin(self, tx: AuthorizationTransaction) -> bool:
        return any(
            role in {"university_admin", "admin"}
            for role in (str(getattr(tx.principal, "role", "")),)
        ) or any(
            str(getattr(a, "role", "")) in {"university_admin", "admin"}
            for a in getattr(tx, "assignments", [])
        )

    def _is_admin_or_staff(self, tx: AuthorizationTransaction) -> bool:
        return any(
            role in {"university_admin", "admin", "exam_admin", "invigilator"}
            for role in (str(getattr(tx.principal, "role", "")),)
        ) or any(
            str(getattr(a, "role", ""))
            in {"university_admin", "admin", "exam_admin", "invigilator"}
            for a in getattr(tx, "assignments", [])
        )

    async def lookup_idempotency(self, current: UserSession, key: str) -> IdempotencyRecord | None:
        async with self.access.transaction(current) as tx:
            stmt = select(IdempotencyRecordRow).where(
                IdempotencyRecordRow.institution_id == tx.principal.institution_id,
                IdempotencyRecordRow.idempotency_key == key,
            )
            row = (await tx.session.execute(stmt)).scalar_one_or_none()
            if not row:
                return None
            if row.expires_at < datetime.now(UTC):
                # Expired idempotency record
                return None

            return IdempotencyRecord(
                id=row.id,
                institution_id=row.institution_id,
                idempotency_key=row.idempotency_key,
                request_path=row.request_path,
                request_hash=row.request_hash,
                response_status=row.response_status,
                response_body=row.response_body,
                created_at=row.created_at,
                expires_at=row.expires_at,
            )

    async def record_idempotency(
        self,
        current: UserSession,
        key: str,
        path: str,
        request_hash: str,
        status: int,
        body: str,
        ttl_seconds: int = 86400,
    ) -> IdempotencyRecord:
        now = datetime.now(UTC)
        expires = now + timedelta(seconds=ttl_seconds)
        record_id = uuid.uuid4()

        async with self.access.transaction(current) as tx:
            row = IdempotencyRecordRow(
                id=record_id,
                institution_id=tx.principal.institution_id,
                idempotency_key=key,
                request_path=path,
                request_hash=request_hash,
                response_status=status,
                response_body=body,
                created_at=now,
                expires_at=expires,
            )
            tx.session.add(row)
            await tx.session.flush()

            return IdempotencyRecord(
                id=record_id,
                institution_id=tx.principal.institution_id,
                idempotency_key=key,
                request_path=path,
                request_hash=request_hash,
                response_status=status,
                response_body=body,
                created_at=now,
                expires_at=expires,
            )

    async def purge_expired_idempotency(self, current: UserSession) -> int:
        async with self.access.transaction(current) as tx:
            if not self._is_university_admin(tx):
                raise ApiError(
                    status_code=403, code="FORBIDDEN", message="Admin privilege required"
                )
            stmt = delete(IdempotencyRecordRow).where(
                IdempotencyRecordRow.institution_id == tx.principal.institution_id,
                IdempotencyRecordRow.expires_at <= datetime.now(UTC),
            )
            result = await tx.session.execute(stmt)
            return int(getattr(result, "rowcount", 0) or 0)

    async def get_telemetry_report(self, current: UserSession) -> TelemetryReport:
        async with self.access.transaction(current) as tx:
            if not self._is_admin_or_staff(tx):
                raise ApiError(
                    status_code=403, code="FORBIDDEN", message="Staff privilege required"
                )
            return self.engine.compile_telemetry_report(tx.principal.institution_id)

    async def get_active_alarms(self, current: UserSession) -> list[AlarmRecord]:
        async with self.access.transaction(current) as tx:
            if not self._is_admin_or_staff(tx):
                raise ApiError(
                    status_code=403, code="FORBIDDEN", message="Staff privilege required"
                )
            return self.engine.evaluate_alarms()

    async def get_deep_health(self, current: UserSession) -> DeepHealthReport:
        async with self.access.transaction(current) as tx:
            if not self._is_university_admin(tx):
                raise ApiError(
                    status_code=403, code="FORBIDDEN", message="University admin privilege required"
                )
            return await self.engine.check_deep_health()

    async def save_telemetry_snapshot(
        self, current: UserSession, snapshot_type: SnapshotType = SnapshotType.PERIODIC_ROLLUP
    ) -> uuid.UUID:
        async with self.access.transaction(current) as tx:
            if not self._is_university_admin(tx):
                raise ApiError(
                    status_code=403, code="FORBIDDEN", message="University admin privilege required"
                )

            report = self.engine.compile_telemetry_report(tx.principal.institution_id)
            alarms = [a.model_dump(mode="json") for a in report.active_alarms]
            metrics_payload = report.model_dump(mode="json")

            snapshot_id = uuid.uuid4()
            row = TelemetrySnapshotRow(
                id=snapshot_id,
                institution_id=tx.principal.institution_id,
                snapshot_type=str(snapshot_type),
                metrics=metrics_payload,
                alarms_active=alarms,
                recorded_at=datetime.now(UTC),
            )
            tx.session.add(row)
            await tx.session.flush()
            return snapshot_id

    async def list_telemetry_snapshots(
        self, current: UserSession, limit: int = 20
    ) -> list[dict[str, Any]]:
        async with self.access.transaction(current) as tx:
            if not self._is_university_admin(tx):
                raise ApiError(
                    status_code=403, code="FORBIDDEN", message="University admin privilege required"
                )

            stmt = (
                select(TelemetrySnapshotRow)
                .where(TelemetrySnapshotRow.institution_id == tx.principal.institution_id)
                .order_by(desc(TelemetrySnapshotRow.recorded_at))
                .limit(min(limit, 100))
            )
            rows = (await tx.session.execute(stmt)).scalars().all()
            return [
                {
                    "id": str(r.id),
                    "institution_id": str(r.institution_id),
                    "snapshot_type": r.snapshot_type,
                    "recorded_at": r.recorded_at.isoformat(),
                    "active_alarms_count": len(r.alarms_active),
                }
                for r in rows
            ]

    list_snapshots = list_telemetry_snapshots
