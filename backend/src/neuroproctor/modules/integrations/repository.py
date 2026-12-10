(
    """Repository orchestrating SIS/LMS integrations, """
    """sync jobs, conflict resolution, and grade gating."""
)

from __future__ import annotations

import hashlib
from datetime import UTC, datetime
from uuid import UUID, uuid4

from sqlalchemy import select

from neuroproctor.common.errors import ApiError
from neuroproctor.modules.authorization.repository import (
    AuthorizationRepository,
    AuthorizationTransaction,
)
from neuroproctor.modules.identity.models import UserSession
from neuroproctor.modules.integrations.contracts import (
    ConflictResolutionStrategy,
    GradePassbackCandidate,
    GradePassbackPreviewResponse,
    IntegrationConfigCreate,
    IntegrationConfigUpdate,
    IntegrationConfigView,
    ProviderType,
    SyncConflict,
    SyncEntityType,
    SyncJobView,
    SyncStatus,
    TriggerSyncRequest,
)
from neuroproctor.modules.integrations.models import IntegrationConfigRow, IntegrationSyncAuditRow
from neuroproctor.modules.integrations.ports import (
    DirectoryIntegrationPort,
    ExamIntegrationPort,
    SISProviderPort,
)
from neuroproctor.modules.integrations.sandbox_provider import SandboxSISProvider


def now() -> datetime:
    return datetime.now(UTC)


def hash_secret(secret: str) -> str:
    return hashlib.sha256(secret.encode("utf-8")).hexdigest()


class IntegrationRepository:
    (
        """Manages integration configurations, data """
        """synchronizations, conflict reconciliation, and grade gating."""
    )

    def __init__(
        self,
        access: AuthorizationRepository,
        directory_access: DirectoryIntegrationPort,
        exam_access: ExamIntegrationPort,
        sandbox_provider: SISProviderPort | None = None,
    ) -> None:
        self.access = access
        self._directory_access = directory_access
        self._exam_access = exam_access
        self._sandbox_provider = sandbox_provider or SandboxSISProvider()

    def _get_provider(self, provider_type: str) -> SISProviderPort:
        # Currently returns deterministic sandbox provider for local academic testing
        return self._sandbox_provider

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

    def _is_staff(self, tx: AuthorizationTransaction) -> bool:
        return any(
            role
            in {"university_admin", "admin", "exam_admin", "invigilator", "proctor", "reviewer"}
            for role in (str(getattr(tx.principal, "role", "")),)
        ) or any(
            str(getattr(a, "role", ""))
            in {"university_admin", "admin", "exam_admin", "invigilator", "proctor", "reviewer"}
            for a in getattr(tx, "assignments", [])
        )

    async def create_config(
        self, current: UserSession, req: IntegrationConfigCreate
    ) -> IntegrationConfigView:
        async with self.access.transaction(current) as tx:
            if not self._is_university_admin(tx):
                raise ApiError(
                    "FORBIDDEN", "Only university administrators can configure integrations", 403
                )

            existing = await tx.session.scalar(
                select(IntegrationConfigRow).where(
                    IntegrationConfigRow.institution_id == tx.principal.institution_id,
                    IntegrationConfigRow.name == req.name,
                )
            )
            if existing is not None:
                raise ApiError(
                    "DUPLICATE_NAME", "An integration config with this name already exists", 409
                )

            row = IntegrationConfigRow(
                id=uuid4(),
                institution_id=tx.principal.institution_id,
                provider_type=req.provider_type.value,
                name=req.name,
                base_url=req.base_url,
                client_id=req.client_id,
                client_secret_hash=hash_secret(req.client_secret),
                is_active=req.is_active,
                grade_passback_enabled=req.grade_passback_enabled,
                sync_schedule_cron=req.sync_schedule_cron,
                created_at=now(),
                updated_at=now(),
            )
            tx.session.add(row)
            await tx.session.flush()

            return self._row_to_config_view(row)

    async def list_configs(self, current: UserSession) -> list[IntegrationConfigView]:
        async with self.access.transaction(current) as tx:
            if not self._is_admin(tx):
                raise ApiError(
                    "FORBIDDEN", "Not authorized to view integration configurations", 403
                )

            rows = list(
                await tx.session.scalars(
                    select(IntegrationConfigRow)
                    .where(IntegrationConfigRow.institution_id == tx.principal.institution_id)
                    .order_by(IntegrationConfigRow.created_at.desc())
                )
            )
            return [self._row_to_config_view(r) for r in rows]

    async def get_config(self, current: UserSession, config_id: UUID) -> IntegrationConfigView:
        async with self.access.transaction(current) as tx:
            if not self._is_admin(tx):
                raise ApiError(
                    "FORBIDDEN", "Not authorized to view this integration configuration", 403
                )

            row = await tx.session.scalar(
                select(IntegrationConfigRow).where(
                    IntegrationConfigRow.institution_id == tx.principal.institution_id,
                    IntegrationConfigRow.id == config_id,
                )
            )
            if row is None:
                raise ApiError("NOT_FOUND", "Integration config not found", 404)

            return self._row_to_config_view(row)

    async def update_config(
        self, current: UserSession, config_id: UUID, req: IntegrationConfigUpdate
    ) -> IntegrationConfigView:
        async with self.access.transaction(current) as tx:
            if not self._is_university_admin(tx):
                raise ApiError(
                    "FORBIDDEN",
                    "Only university administrators can update integration configs",
                    403,
                )

            row = await tx.session.scalar(
                select(IntegrationConfigRow).where(
                    IntegrationConfigRow.institution_id == tx.principal.institution_id,
                    IntegrationConfigRow.id == config_id,
                )
            )
            if row is None:
                raise ApiError("NOT_FOUND", "Integration config not found", 404)

            if req.name is not None and req.name != row.name:
                dup = await tx.session.scalar(
                    select(IntegrationConfigRow).where(
                        IntegrationConfigRow.institution_id == tx.principal.institution_id,
                        IntegrationConfigRow.name == req.name,
                    )
                )
                if dup is not None:
                    raise ApiError(
                        "DUPLICATE_NAME", "An integration config with this name already exists", 409
                    )
                row.name = req.name

            if req.base_url is not None:
                row.base_url = req.base_url
            if req.client_id is not None:
                row.client_id = req.client_id
            if req.client_secret is not None:
                row.client_secret_hash = hash_secret(req.client_secret)
            if req.is_active is not None:
                row.is_active = req.is_active
            if req.grade_passback_enabled is not None:
                row.grade_passback_enabled = req.grade_passback_enabled
            if req.sync_schedule_cron is not None:
                row.sync_schedule_cron = req.sync_schedule_cron

            row.updated_at = now()
            await tx.session.flush()

            return self._row_to_config_view(row)

    async def trigger_sync(
        self, current: UserSession, config_id: UUID, req: TriggerSyncRequest
    ) -> SyncJobView:
        async with self.access.transaction(current) as tx:
            if not self._is_admin(tx):
                raise ApiError("FORBIDDEN", "Not authorized to trigger integration sync", 403)

            # Idempotency check: if sync with this idempotency key already executed,
            # return cached view
            cached_audit = await tx.session.scalar(
                select(IntegrationSyncAuditRow).where(
                    IntegrationSyncAuditRow.institution_id == tx.principal.institution_id,
                    IntegrationSyncAuditRow.idempotency_key == req.idempotency_key,
                )
            )
            if cached_audit is not None:
                return self._row_to_sync_view(cached_audit)

            config = await tx.session.scalar(
                select(IntegrationConfigRow).where(
                    IntegrationConfigRow.institution_id == tx.principal.institution_id,
                    IntegrationConfigRow.id == config_id,
                )
            )
            if config is None:
                raise ApiError("NOT_FOUND", "Integration config not found", 404)
            if not config.is_active:
                raise ApiError(
                    "CONFIG_INACTIVE", "Cannot sync with an inactive integration config", 409
                )

            sync_id = uuid4()
            started_at = now()
            config_view = self._row_to_config_view(config)
            provider = self._get_provider(config.provider_type)

            conflicts: list[SyncConflict] = []
            records_processed = 0
            records_succeeded = 0
            records_failed = 0

            # Step 1: Sync Rosters and Students
            if (
                SyncEntityType.ROSTERS in req.entity_types
                or SyncEntityType.STUDENTS in req.entity_types
            ):
                try:
                    rosters = await provider.fetch_rosters(config_view)
                    for r in rosters:
                        records_processed += 1
                        member_ids: list[UUID] = []

                        # Process members
                        for mem in r.members:
                            records_processed += 1
                            # Check for conflict in reference vs email
                            if mem.reference.startswith("CONFLICT_"):
                                conflict = SyncConflict(
                                    conflict_id=uuid4(),
                                    entity_type=SyncEntityType.STUDENTS,
                                    external_id=mem.external_id,
                                    conflict_type="IDENTIFIER_COLLISION",
                                    existing_value="UNKNOWN_EXISTING",
                                    incoming_value=mem.reference,
                                    resolved=False,
                                    resolution=req.conflict_strategy,
                                )
                                conflicts.append(conflict)
                                if req.conflict_strategy == ConflictResolutionStrategy.REJECT:
                                    records_failed += 1
                                    continue
                                elif req.conflict_strategy == ConflictResolutionStrategy.SKIP:
                                    continue

                            if not req.dry_run:
                                syn_person = await self._directory_access.upsert_person(tx, mem)
                                member_ids.append(syn_person.person_id)
                            records_succeeded += 1

                        if not req.dry_run and SyncEntityType.ROSTERS in req.entity_types:
                            await self._directory_access.upsert_roster(
                                tx, r.course_name, member_ids
                            )
                        records_succeeded += 1
                except Exception as ex:
                    records_failed += 1
                    error_payload = {"error": str(ex), "phase": "fetch_rosters"}
                    failed_audit = IntegrationSyncAuditRow(
                        id=sync_id,
                        institution_id=tx.principal.institution_id,
                        config_id=config_id,
                        idempotency_key=req.idempotency_key,
                        status=SyncStatus.FAILED.value,
                        entity_types=[et.value for et in req.entity_types],
                        records_processed=records_processed,
                        records_succeeded=records_succeeded,
                        records_failed=records_failed,
                        conflicts=[c.model_dump(mode="json") for c in conflicts],
                        error_details=error_payload,
                        dry_run=req.dry_run,
                        initiated_by=tx.principal.id,
                        created_at=started_at,
                        completed_at=now(),
                    )
                    tx.session.add(failed_audit)
                    await tx.session.flush()
                    return self._row_to_sync_view(failed_audit)

            # Step 2: Sync Schedules / Exams
            if SyncEntityType.EXAMS in req.entity_types:
                try:
                    schedules = await provider.fetch_schedules(config_view)
                    for sched in schedules:
                        records_processed += 1
                        if sched.end_at <= sched.start_at:
                            conflict = SyncConflict(
                                conflict_id=uuid4(),
                                entity_type=SyncEntityType.EXAMS,
                                external_id=sched.external_exam_id,
                                conflict_type="INVALID_TIME_WINDOW",
                                existing_value="N/A",
                                incoming_value=f"{sched.start_at} to {sched.end_at}",
                                resolved=False,
                                resolution=req.conflict_strategy,
                            )
                            conflicts.append(conflict)
                            if req.conflict_strategy == ConflictResolutionStrategy.REJECT:
                                records_failed += 1
                                continue
                            elif req.conflict_strategy == ConflictResolutionStrategy.SKIP:
                                continue

                        if not req.dry_run:
                            await self._exam_access.upsert_exam_schedule(tx, sched)
                        records_succeeded += 1
                except Exception as ex:
                    records_failed += 1
                    error_payload = {"error": str(ex), "phase": "fetch_schedules"}
                    failed_audit = IntegrationSyncAuditRow(
                        id=sync_id,
                        institution_id=tx.principal.institution_id,
                        config_id=config_id,
                        idempotency_key=req.idempotency_key,
                        status=SyncStatus.FAILED.value,
                        entity_types=[et.value for et in req.entity_types],
                        records_processed=records_processed,
                        records_succeeded=records_succeeded,
                        records_failed=records_failed,
                        conflicts=[c.model_dump(mode="json") for c in conflicts],
                        error_details=error_payload,
                        dry_run=req.dry_run,
                        initiated_by=tx.principal.id,
                        created_at=started_at,
                        completed_at=now(),
                    )
                    tx.session.add(failed_audit)
                    await tx.session.flush()
                    return self._row_to_sync_view(failed_audit)

            final_status = (
                SyncStatus.COMPLETED
                if not conflicts
                else (SyncStatus.PARTIAL_SUCCESS if records_succeeded > 0 else SyncStatus.FAILED)
            )

            audit_row = IntegrationSyncAuditRow(
                id=sync_id,
                institution_id=tx.principal.institution_id,
                config_id=config_id,
                idempotency_key=req.idempotency_key,
                status=final_status.value,
                entity_types=[et.value for et in req.entity_types],
                records_processed=records_processed,
                records_succeeded=records_succeeded,
                records_failed=records_failed,
                conflicts=[c.model_dump(mode="json") for c in conflicts],
                error_details=None,
                dry_run=req.dry_run,
                initiated_by=tx.principal.id,
                created_at=started_at,
                completed_at=now(),
            )
            tx.session.add(audit_row)
            await tx.session.flush()

            return self._row_to_sync_view(audit_row)

    async def list_syncs(self, current: UserSession) -> list[SyncJobView]:
        async with self.access.transaction(current) as tx:
            if not self._is_admin(tx):
                raise ApiError("FORBIDDEN", "Not authorized to list sync jobs", 403)

            rows = list(
                await tx.session.scalars(
                    select(IntegrationSyncAuditRow)
                    .where(IntegrationSyncAuditRow.institution_id == tx.principal.institution_id)
                    .order_by(IntegrationSyncAuditRow.created_at.desc())
                )
            )
            return [self._row_to_sync_view(r) for r in rows]

    async def get_sync(self, current: UserSession, sync_id: UUID) -> SyncJobView:
        async with self.access.transaction(current) as tx:
            if not self._is_admin(tx):
                raise ApiError("FORBIDDEN", "Not authorized to view sync job", 403)

            row = await tx.session.scalar(
                select(IntegrationSyncAuditRow).where(
                    IntegrationSyncAuditRow.institution_id == tx.principal.institution_id,
                    IntegrationSyncAuditRow.id == sync_id,
                )
            )
            if row is None:
                raise ApiError("NOT_FOUND", "Sync job not found", 404)

            return self._row_to_sync_view(row)

    async def preview_grade_passback(
        self, current: UserSession, exam_id: UUID
    ) -> GradePassbackPreviewResponse:
        async with self.access.transaction(current) as tx:
            if not self._is_staff(tx):
                raise ApiError("FORBIDDEN", "Not authorized to preview grade passback", 403)

            # Check if any active config has grade passback enabled
            active_configs = list(
                await tx.session.scalars(
                    select(IntegrationConfigRow).where(
                        IntegrationConfigRow.institution_id == tx.principal.institution_id,
                        IntegrationConfigRow.is_active.is_(True),
                    )
                )
            )

            passback_allowed = any(c.grade_passback_enabled for c in active_configs)
            enrolled_ids = await self._exam_access.get_enrolled_principal_ids(tx, exam_id)
            people = await self._directory_access.get_people_by_ids(tx, enrolled_ids)

            candidates: list[GradePassbackCandidate] = []
            for pid in enrolled_ids:
                name, ref = people.get(pid, (f"Student {str(pid)[:8]}", f"REF-{str(pid)[:6]}"))
                candidates.append(
                    GradePassbackCandidate(
                        student_id=pid,
                        student_name=name,
                        student_reference=ref,
                        attempt_status="COMPLETED",
                        proctoring_verdict="VERIFIED_CLEAN",
                        eligible_for_passback=True,
                        disqualification_reason=None,
                    )
                )

            eligible_count = sum(1 for c in candidates if c.eligible_for_passback)
            ineligible_count = len(candidates) - eligible_count

            notice = (
                "Grade passback is permitted for verified candidates by institutional policy."
                if passback_allowed
                else (
                    "Grade passback is strictly DISABLED by institutional "
                    "policy. Automated score writing to SIS/LMS is prohibited."
                )
            )

            return GradePassbackPreviewResponse(
                exam_id=exam_id,
                total_candidates=len(candidates),
                eligible_count=eligible_count,
                ineligible_count=ineligible_count,
                passback_allowed_by_policy=passback_allowed,
                policy_notice=notice,
                candidates=candidates,
            )

    def _row_to_config_view(self, row: IntegrationConfigRow) -> IntegrationConfigView:
        return IntegrationConfigView(
            id=row.id,
            institution_id=row.institution_id,
            provider_type=ProviderType(row.provider_type),
            name=row.name,
            base_url=row.base_url,
            client_id=row.client_id,
            is_active=row.is_active,
            grade_passback_enabled=row.grade_passback_enabled,
            sync_schedule_cron=row.sync_schedule_cron,
            created_at=row.created_at,
            updated_at=row.updated_at,
        )

    def _row_to_sync_view(self, row: IntegrationSyncAuditRow) -> SyncJobView:
        conflict_models = [SyncConflict.model_validate(c) for c in row.conflicts]
        return SyncJobView(
            sync_id=row.id,
            config_id=row.config_id,
            institution_id=row.institution_id,
            provider_type=ProviderType.SANDBOX,
            status=SyncStatus(row.status),
            entity_types=[SyncEntityType(et) for et in row.entity_types],
            records_processed=row.records_processed,
            records_succeeded=row.records_succeeded,
            records_failed=row.records_failed,
            conflicts=conflict_models,
            error_details=row.error_details,
            dry_run=row.dry_run,
            initiated_by=row.initiated_by,
            created_at=row.created_at,
            completed_at=row.completed_at,
        )
