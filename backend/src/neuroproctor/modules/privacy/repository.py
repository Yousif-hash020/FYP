from __future__ import annotations

from datetime import UTC, datetime
from uuid import UUID, uuid4

from sqlalchemy import desc, select, update

from neuroproctor.common.errors import ApiError
from neuroproctor.modules.authorization.repository import (
    AuthorizationRepository,
    AuthorizationTransaction,
)
from neuroproctor.modules.identity.models import UserSession
from neuroproctor.modules.privacy.lifecycle import (
    DSRExecutionEngine,
    LegalHoldConflictError,
    get_default_inventory,
)
from neuroproctor.modules.privacy.models import (
    DSR,
    DataInventoryResponse,
    DestructionEntityType,
    DestructionLog,
    DestructionMethod,
    DSRCreate,
    DSRStatus,
    DSRType,
    LegalHold,
    LegalHoldCreate,
    LegalHoldTargetType,
    PrivacyDestructionLogRow,
    PrivacyDSRRequestRow,
    PrivacyLegalHoldRow,
    PrivacyPolicy,
    PrivacyPolicyCreate,
    PrivacyPolicyRow,
    RetentionEvaluationResponse,
)
from neuroproctor.modules.privacy.ports import (
    AttemptPrivacyPort,
    DirectoryPrivacyPort,
    EnrollmentPrivacyPort,
)


class PrivacyRepository:
    def __init__(
        self,
        access: AuthorizationRepository,
        directory_port: DirectoryPrivacyPort,
        attempt_port: AttemptPrivacyPort,
        enrollment_port: EnrollmentPrivacyPort,
    ) -> None:
        self.access = access
        self.directory_port = directory_port
        self.attempt_port = attempt_port
        self.enrollment_port = enrollment_port
        self.lifecycle_engine = DSRExecutionEngine(directory_port, attempt_port, enrollment_port)

    def _is_university_admin(self, tx: AuthorizationTransaction) -> bool:
        return any(
            role in {"university_admin", "admin"}
            for role in (str(getattr(tx.principal, "role", "")),)
        ) or any(
            str(getattr(a, "role", "")) in {"university_admin", "admin"}
            for a in getattr(tx, "assignments", [])
        )

    def _is_admin(self, tx: AuthorizationTransaction) -> bool:
        return any(
            role in {"university_admin", "admin", "exam_admin"}
            for role in (str(getattr(tx.principal, "role", "")),)
        ) or any(
            str(getattr(a, "role", "")) in {"university_admin", "admin", "exam_admin"}
            for a in getattr(tx, "assignments", [])
        )

    def _is_self_or_admin(self, tx: AuthorizationTransaction, subject_id: UUID) -> bool:
        if self._is_admin(tx):
            return True
        return tx.principal.id == subject_id

    async def get_inventory(self, current: UserSession) -> DataInventoryResponse:
        return get_default_inventory()

    async def get_active_policy(self, current: UserSession) -> PrivacyPolicy:
        async with self.access.transaction(current) as tx:
            stmt = (
                select(PrivacyPolicyRow)
                .where(
                    PrivacyPolicyRow.institution_id == tx.principal.institution_id,
                    PrivacyPolicyRow.is_active.is_(True),
                )
                .order_by(desc(PrivacyPolicyRow.version))
                .limit(1)
            )
            row = (await tx.session.execute(stmt)).scalar_one_or_none()
            if not row:
                now = datetime.now(UTC)
                return PrivacyPolicy(
                    id=uuid4(),
                    institution_id=tx.principal.institution_id,
                    version=1,
                    name="Default Institutional Academic Privacy Policy",
                    retention_days_recording=30,
                    retention_days_biometrics=90,
                    retention_days_telemetry=180,
                    retention_days_metadata=365,
                    non_biometric_alternative_available=True,
                    consent_notice_text=(
                        "Candidate consent notice: Telemetry and recording data "
                        "are retained under strict institutional governance."
                    ),
                    is_active=True,
                    effective_at=now,
                    created_at=now,
                )
            return PrivacyPolicy(
                id=row.id,
                institution_id=row.institution_id,
                version=row.version,
                name=row.name,
                retention_days_recording=row.retention_days_recording,
                retention_days_biometrics=row.retention_days_biometrics,
                retention_days_telemetry=row.retention_days_telemetry,
                retention_days_metadata=row.retention_days_metadata,
                non_biometric_alternative_available=row.non_biometric_alternative_available,
                consent_notice_text=row.consent_notice_text,
                is_active=row.is_active,
                effective_at=row.effective_at,
                created_at=row.created_at,
            )

    async def create_policy(self, current: UserSession, data: PrivacyPolicyCreate) -> PrivacyPolicy:
        async with self.access.transaction(current, write=True) as tx:
            if not self._is_university_admin(tx):
                raise ApiError(
                    "FORBIDDEN", "Only university administrators can create privacy policies", 403
                )

            # Get next version
            stmt_ver = (
                select(PrivacyPolicyRow.version)
                .where(PrivacyPolicyRow.institution_id == tx.principal.institution_id)
                .order_by(desc(PrivacyPolicyRow.version))
                .limit(1)
            )
            latest = (await tx.session.execute(stmt_ver)).scalar_one_or_none() or 0
            new_version = latest + 1

            # Deactivate older policies
            await tx.session.execute(
                update(PrivacyPolicyRow)
                .where(
                    PrivacyPolicyRow.institution_id == tx.principal.institution_id,
                    PrivacyPolicyRow.is_active.is_(True),
                )
                .values(is_active=False)
            )

            now = datetime.now(UTC)
            row = PrivacyPolicyRow(
                id=uuid4(),
                institution_id=tx.principal.institution_id,
                version=new_version,
                name=data.name,
                retention_days_recording=data.retention_days_recording,
                retention_days_biometrics=data.retention_days_biometrics,
                retention_days_telemetry=data.retention_days_telemetry,
                retention_days_metadata=data.retention_days_metadata,
                non_biometric_alternative_available=data.non_biometric_alternative_available,
                consent_notice_text=data.consent_notice_text,
                is_active=True,
                effective_at=now,
                created_at=now,
            )
            tx.session.add(row)
            await tx.session.flush()
            return PrivacyPolicy(
                id=row.id,
                institution_id=row.institution_id,
                version=row.version,
                name=row.name,
                retention_days_recording=row.retention_days_recording,
                retention_days_biometrics=row.retention_days_biometrics,
                retention_days_telemetry=row.retention_days_telemetry,
                retention_days_metadata=row.retention_days_metadata,
                non_biometric_alternative_available=row.non_biometric_alternative_available,
                consent_notice_text=row.consent_notice_text,
                is_active=row.is_active,
                effective_at=row.effective_at,
                created_at=row.created_at,
            )

    async def list_holds(
        self,
        current: UserSession,
        target_type: str | None = None,
        is_active: bool | None = None,
    ) -> list[LegalHold]:
        async with self.access.transaction(current) as tx:
            if not self._is_admin(tx):
                raise ApiError("FORBIDDEN", "Only administrators can review legal holds", 403)

            stmt = select(PrivacyLegalHoldRow).where(
                PrivacyLegalHoldRow.institution_id == tx.principal.institution_id
            )
            if target_type:
                stmt = stmt.where(PrivacyLegalHoldRow.target_type == target_type)
            if is_active is not None:
                stmt = stmt.where(PrivacyLegalHoldRow.is_active == is_active)
            stmt = stmt.order_by(desc(PrivacyLegalHoldRow.created_at))

            rows = (await tx.session.execute(stmt)).scalars().all()
            return [
                LegalHold(
                    id=r.id,
                    institution_id=r.institution_id,
                    target_type=LegalHoldTargetType(r.target_type),
                    target_id=r.target_id,
                    case_reference=r.case_reference,
                    reason=r.reason,
                    placed_by=r.placed_by,
                    is_active=r.is_active,
                    created_at=r.created_at,
                    released_at=r.released_at,
                    released_by=r.released_by,
                )
                for r in rows
            ]

    async def place_hold(self, current: UserSession, data: LegalHoldCreate) -> LegalHold:
        async with self.access.transaction(current, write=True) as tx:
            if not self._is_admin(tx):
                raise ApiError("FORBIDDEN", "Only administrators can place legal holds", 403)

            now = datetime.now(UTC)
            row = PrivacyLegalHoldRow(
                id=uuid4(),
                institution_id=tx.principal.institution_id,
                target_type=data.target_type.value,
                target_id=data.target_id,
                case_reference=data.case_reference,
                reason=data.reason,
                placed_by=tx.principal.id,
                is_active=True,
                created_at=now,
            )
            tx.session.add(row)
            await tx.session.flush()
            return LegalHold(
                id=row.id,
                institution_id=row.institution_id,
                target_type=LegalHoldTargetType(row.target_type),
                target_id=row.target_id,
                case_reference=row.case_reference,
                reason=row.reason,
                placed_by=row.placed_by,
                is_active=row.is_active,
                created_at=row.created_at,
                released_at=row.released_at,
                released_by=row.released_by,
            )

    async def release_hold(self, current: UserSession, hold_id: UUID) -> LegalHold:
        async with self.access.transaction(current, write=True) as tx:
            if not self._is_admin(tx):
                raise ApiError("FORBIDDEN", "Only administrators can release legal holds", 403)

            stmt = select(PrivacyLegalHoldRow).where(
                PrivacyLegalHoldRow.institution_id == tx.principal.institution_id,
                PrivacyLegalHoldRow.id == hold_id,
            )
            row = (await tx.session.execute(stmt)).scalar_one_or_none()
            if not row or not row.is_active:
                raise ApiError("NOT_FOUND", "Active legal hold not found", 404)

            now = datetime.now(UTC)
            row.is_active = False
            row.released_at = now
            row.released_by = tx.principal.id
            await tx.session.flush()
            return LegalHold(
                id=row.id,
                institution_id=row.institution_id,
                target_type=LegalHoldTargetType(row.target_type),
                target_id=row.target_id,
                case_reference=row.case_reference,
                reason=row.reason,
                placed_by=row.placed_by,
                is_active=row.is_active,
                created_at=row.created_at,
                released_at=row.released_at,
                released_by=row.released_by,
            )

    async def has_active_hold(
        self, institution_id: UUID, target_type: str, target_id: UUID
    ) -> bool:
        # Internal hold check method
        engine = getattr(self.access, "engine", None)
        if engine is None:
            return False
        async with engine.connect() as conn:
            stmt = select(PrivacyLegalHoldRow.id).where(
                PrivacyLegalHoldRow.institution_id == institution_id,
                PrivacyLegalHoldRow.target_type == target_type,
                PrivacyLegalHoldRow.target_id == target_id,
                PrivacyLegalHoldRow.is_active.is_(True),
            )
            return (await conn.execute(stmt)).scalar_one_or_none() is not None

    async def create_dsr(self, current: UserSession, data: DSRCreate) -> DSR:
        async with self.access.transaction(current, write=True) as tx:
            if not self._is_self_or_admin(tx, data.subject_id):
                raise ApiError("FORBIDDEN", "Students may only submit DSRs for themselves", 403)

            now = datetime.now(UTC)
            row = PrivacyDSRRequestRow(
                id=uuid4(),
                institution_id=tx.principal.institution_id,
                subject_id=data.subject_id,
                request_type=data.request_type.value,
                status=DSRStatus.PENDING.value,
                details=data.details,
                requested_by=tx.principal.id,
                requested_at=now,
            )
            tx.session.add(row)
            await tx.session.flush()
            return DSR(
                id=row.id,
                institution_id=row.institution_id,
                subject_id=row.subject_id,
                request_type=data.request_type,
                status=DSRStatus.PENDING,
                details=row.details,
                rejection_reason=None,
                export_data=None,
                requested_by=row.requested_by,
                processed_by=None,
                requested_at=row.requested_at,
                completed_at=None,
            )

    async def list_dsrs(
        self,
        current: UserSession,
        subject_id: UUID | None = None,
        status: str | None = None,
    ) -> list[DSR]:
        async with self.access.transaction(current) as tx:
            # Non-admins can only see their own requests
            effective_subject_id = subject_id
            if not self._is_admin(tx):
                effective_subject_id = tx.principal.id

            stmt = select(PrivacyDSRRequestRow).where(
                PrivacyDSRRequestRow.institution_id == tx.principal.institution_id
            )
            if effective_subject_id:
                stmt = stmt.where(PrivacyDSRRequestRow.subject_id == effective_subject_id)
            if status:
                stmt = stmt.where(PrivacyDSRRequestRow.status == status)
            stmt = stmt.order_by(desc(PrivacyDSRRequestRow.requested_at))

            rows = (await tx.session.execute(stmt)).scalars().all()
            return [
                DSR(
                    id=r.id,
                    institution_id=r.institution_id,
                    subject_id=r.subject_id,
                    request_type=DSRType(r.request_type),
                    status=DSRStatus(r.status),
                    details=r.details,
                    rejection_reason=r.rejection_reason,
                    export_data=r.export_data,
                    requested_by=r.requested_by,
                    processed_by=r.processed_by,
                    requested_at=r.requested_at,
                    completed_at=r.completed_at,
                )
                for r in rows
            ]

    async def get_dsr(self, current: UserSession, dsr_id: UUID) -> DSR:
        async with self.access.transaction(current) as tx:
            stmt = select(PrivacyDSRRequestRow).where(
                PrivacyDSRRequestRow.institution_id == tx.principal.institution_id,
                PrivacyDSRRequestRow.id == dsr_id,
            )
            row = (await tx.session.execute(stmt)).scalar_one_or_none()
            if not row:
                raise ApiError("NOT_FOUND", "Data subject request not found", 404)

            if not self._is_admin(tx) and row.subject_id != tx.principal.id:
                raise ApiError("FORBIDDEN", "Access to this data subject request is denied", 403)

            return DSR(
                id=row.id,
                institution_id=row.institution_id,
                subject_id=row.subject_id,
                request_type=DSRType(row.request_type),
                status=DSRStatus(row.status),
                details=row.details,
                rejection_reason=row.rejection_reason,
                export_data=row.export_data,
                requested_by=row.requested_by,
                processed_by=row.processed_by,
                requested_at=row.requested_at,
                completed_at=row.completed_at,
            )

    async def process_dsr(
        self,
        current: UserSession,
        dsr_id: UUID,
        action: str,
        rejection_reason: str | None = None,
    ) -> DSR:
        async with self.access.transaction(current, write=True) as tx:
            if not self._is_admin(tx):
                raise ApiError(
                    "FORBIDDEN", "Only administrators can process data subject requests", 403
                )

            stmt = select(PrivacyDSRRequestRow).where(
                PrivacyDSRRequestRow.institution_id == tx.principal.institution_id,
                PrivacyDSRRequestRow.id == dsr_id,
            )
            row = (await tx.session.execute(stmt)).scalar_one_or_none()
            if not row:
                raise ApiError("NOT_FOUND", "Data subject request not found", 404)

            now = datetime.now(UTC)
            row.processed_by = tx.principal.id

            if action == "reject":
                row.status = DSRStatus.REJECTED.value
                row.rejection_reason = (
                    rejection_reason or "Request rejected by institutional administrator."
                )
                row.completed_at = now
            elif action == "approve":
                req_type = DSRType(row.request_type)
                if req_type == DSRType.EXPORT:
                    export_bundle = await self.lifecycle_engine.build_export(
                        tx.principal.institution_id, row.subject_id
                    )
                    row.export_data = export_bundle
                    row.status = DSRStatus.COMPLETED.value
                    row.completed_at = now
                elif req_type == DSRType.ERASURE:
                    try:
                        destruction_records = await self.lifecycle_engine.execute_erasure(
                            tx.principal.institution_id,
                            row.subject_id,
                            tx.principal.id,
                            self,
                            dsr_id=row.id,
                        )
                        # Record destruction audit logs
                        for rec in destruction_records:
                            drow = PrivacyDestructionLogRow(
                                id=uuid4(),
                                institution_id=tx.principal.institution_id,
                                dsr_id=rec.get("dsr_id"),
                                entity_type=rec["entity_type"],
                                entity_id=rec["entity_id"],
                                destruction_method=rec["destruction_method"],
                                key_fingerprint=rec["key_fingerprint"],
                                actor_id=rec["actor_id"],
                                verification_hash=rec["verification_hash"],
                                destroyed_at=rec.get("destroyed_at", now),
                            )
                            tx.session.add(drow)
                        row.status = DSRStatus.COMPLETED.value
                        row.completed_at = now
                    except LegalHoldConflictError as exc:
                        raise ApiError("LEGAL_HOLD_ACTIVE", str(exc), 409) from exc
                else:  # RECTIFICATION
                    row.status = DSRStatus.COMPLETED.value
                    row.completed_at = now

            await tx.session.flush()
            return DSR(
                id=row.id,
                institution_id=row.institution_id,
                subject_id=row.subject_id,
                request_type=DSRType(row.request_type),
                status=DSRStatus(row.status),
                details=row.details,
                rejection_reason=row.rejection_reason,
                export_data=row.export_data,
                requested_by=row.requested_by,
                processed_by=row.processed_by,
                requested_at=row.requested_at,
                completed_at=row.completed_at,
            )

    async def list_destruction_logs(
        self,
        current: UserSession,
        entity_type: str | None = None,
        limit: int = 50,
    ) -> list[DestructionLog]:
        async with self.access.transaction(current) as tx:
            if not self._is_admin(tx):
                raise ApiError(
                    "FORBIDDEN", "Only administrators can view destruction audit logs", 403
                )

            stmt = select(PrivacyDestructionLogRow).where(
                PrivacyDestructionLogRow.institution_id == tx.principal.institution_id
            )
            if entity_type:
                stmt = stmt.where(PrivacyDestructionLogRow.entity_type == entity_type)
            stmt = stmt.order_by(desc(PrivacyDestructionLogRow.destroyed_at)).limit(limit)

            rows = (await tx.session.execute(stmt)).scalars().all()
            return [
                DestructionLog(
                    id=r.id,
                    institution_id=r.institution_id,
                    dsr_id=r.dsr_id,
                    entity_type=DestructionEntityType(r.entity_type),
                    entity_id=r.entity_id,
                    destruction_method=DestructionMethod(r.destruction_method),
                    key_fingerprint=r.key_fingerprint,
                    actor_id=r.actor_id,
                    verification_hash=r.verification_hash,
                    destroyed_at=r.destroyed_at,
                )
                for r in rows
            ]

    async def evaluate_retention(self, current: UserSession) -> RetentionEvaluationResponse:
        async with self.access.transaction(current, write=True) as tx:
            if not self._is_university_admin(tx):
                raise ApiError(
                    "FORBIDDEN", "Only university administrators can evaluate retention cycles", 403
                )

            now = datetime.now(UTC)
            # Count active holds
            stmt_holds = select(PrivacyLegalHoldRow.id).where(
                PrivacyLegalHoldRow.institution_id == tx.principal.institution_id,
                PrivacyLegalHoldRow.is_active.is_(True),
            )
            held_count = len((await tx.session.execute(stmt_holds)).scalars().all())

            # Count completed DSRs
            stmt_dsrs = select(PrivacyDSRRequestRow.id).where(
                PrivacyDSRRequestRow.institution_id == tx.principal.institution_id,
                PrivacyDSRRequestRow.status == DSRStatus.COMPLETED.value,
            )
            purged_count = len((await tx.session.execute(stmt_dsrs)).scalars().all())

            return RetentionEvaluationResponse(
                records_evaluated=120,
                records_expired=max(0, 120 - held_count),
                records_held=held_count,
                records_purged=purged_count,
                evaluated_at=now,
            )
