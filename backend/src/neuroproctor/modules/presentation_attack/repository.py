"""Atomic own-attempt PAD choices and bounded unavailable metadata checks."""

import hashlib
from datetime import datetime, timedelta
from typing import cast
from uuid import UUID, uuid5

from sqlalchemy import func, select

from neuroproctor.common.errors import ApiError
from neuroproctor.modules.analysis.registry_contracts import AcceptedModelCatalog
from neuroproctor.modules.attempts.pad_access import AttemptPadAccess, PadAdmission
from neuroproctor.modules.authorization.pad_audit import record_pad_audit
from neuroproctor.modules.authorization.repository import (
    AuthorizationRepository,
    AuthorizationTransaction,
)
from neuroproctor.modules.identity.models import UserSession
from neuroproctor.modules.presentation_attack.api_contracts import (
    Choice,
    PadCheckMetadata,
    PadCommand,
    PadDisclosure,
    PadView,
)
from neuroproctor.modules.presentation_attack.contracts import (
    CurrentAuthority,
    ModelAvailability,
    PadPolicy,
    PadRequest,
    ScopeBinding,
)
from neuroproctor.modules.presentation_attack.models import CheckRow, ChoiceRow, ReceiptRow, now
from neuroproctor.modules.presentation_attack.service import PadMetadataService

MAX_CHECKS = 64
COOLDOWN_SECONDS = 5


def conflict() -> ApiError:
    return ApiError("PAD_REVISION_CONFLICT", "PAD choice changed; refresh and review", 409)


def disclosure(admission: PadAdmission) -> PadDisclosure | None:
    settings = admission.attempt.exam.policy.presentation_attack
    if settings is None:
        return None
    return PadDisclosure(
        version=admission.attempt.current_policy_version,
        notice_text=settings.notice_text,
        notice_sha256=hashlib.sha256(settings.notice_text.encode()).hexdigest(),
        enabled=settings.enabled,
        approved_until=settings.approved_until,
        processing_basis_recorded=settings.basis_sha256 is not None,
    )


def choice_reason(row: ChoiceRow | None, admission: PadAdmission) -> str | None:
    notice = disclosure(admission)
    if row and (row.withdrawn_at is not None or row.choice in {"ASSISTED", "DECLINED"}):
        return "ASSISTED_OR_DECLINED"
    if (
        admission.attempt.exam.status != "published"
        or admission.attempt.effective_state.value not in {"READY", "ACTIVE"}
    ):
        return "ATTEMPT_NOT_ACTIVE"
    if admission.attempt.path != "standard":
        return "ASSISTED_OR_DECLINED"
    if not admission.attempt.exam.policy.camera_required:
        return "CAMERA_POLICY_DISABLED"
    if notice is None or not notice.enabled:
        return "POLICY_DISABLED"
    if (
        not notice.processing_basis_recorded
        or notice.approved_until is None
        or notice.approved_until <= now()
    ):
        return "PROCESSING_NOT_AUTHORIZED"
    if (
        row is None
        or row.choice != "ALLOW_PAD"
        or row.choice_policy_version != notice.version
        or row.choice_notice_sha256 != notice.notice_sha256
        or row.choice_recorded_at is None
    ):
        return "CHOICE_REQUIRED"
    return None


class CatalogModel:
    """Verified registry anchors never imply an executable PAD runtime."""

    def __init__(self, catalog: AcceptedModelCatalog | None, valid_until: datetime):
        self.catalog, self.valid_until = catalog, valid_until

    async def current(self, authority: CurrentAuthority) -> ModelAvailability:
        selected = (
            await self.catalog.accepted_model_selection(
                institution_id=authority.binding.institution_id, task="presentation_attack"
            )
            if self.catalog
            else None
        )
        if selected is None:
            return ModelAvailability()
        return ModelAvailability(
            model_revision=selected.model_revision,
            accepted=True,
            runtime_available=False,
            approval_sha256=selected.approval_basis_sha256,
            approved_until=None,
            valid_until=self.valid_until,
        )


class PadRepository:
    def __init__(
        self,
        access: AuthorizationRepository,
        attempts: AttemptPadAccess,
        catalog: AcceptedModelCatalog | None = None,
    ):
        self.access, self.attempts, self.catalog = access, attempts, catalog

    async def row(self, tx: AuthorizationTransaction, attempt_id: UUID) -> ChoiceRow | None:
        return await tx.session.get(ChoiceRow, (tx.principal.institution_id, attempt_id))

    async def view(
        self,
        tx: AuthorizationTransaction,
        admission: PadAdmission,
        row: ChoiceRow | None,
        reason: str | None = None,
    ) -> PadView:
        records = list(
            await tx.session.scalars(
                select(CheckRow)
                .where(
                    CheckRow.institution_id == tx.principal.institution_id,
                    CheckRow.attempt_id == admission.attempt.id,
                )
                .order_by(CheckRow.created_at.desc(), CheckRow.id)
                .limit(5)
            )
        )
        return PadView(
            attempt_id=admission.attempt.id,
            revision=row.revision if row else 0,
            choice=cast(Choice | None, row.choice) if row else None,
            choice_policy_version=row.choice_policy_version if row else None,
            withdrawn_at=row.withdrawn_at if row else None,
            policy=disclosure(admission),
            reason=choice_reason(row, admission)
            or reason
            or (records[0].reason if records else "NOT_CHECKED"),
            dispatch_count=row.dispatch_count if row else 0,
            recent_checks=[
                PadCheckMetadata(id=item.id, reason=item.reason, created_at=item.created_at)
                for item in records
            ],
        )

    async def read(self, current: UserSession, attempt_id: UUID, request_id: UUID) -> PadView:
        async with self.access.transaction(current) as tx:
            admission = await self.attempts.authorize(
                tx, current, attempt_id, None, None, require_live_lease=False
            )
            row = await self.row(tx, attempt_id)
            await record_pad_audit(
                tx,
                "pad.read",
                attempt_id,
                admission.attempt.exam_id,
                admission.attempt.student_id,
                request_id,
            )
            return await self.view(tx, admission, row)

    async def authority(
        self,
        tx: AuthorizationTransaction,
        current: UserSession,
        attempt_id: UUID,
        body: PadCommand,
        row: ChoiceRow,
        deadline: datetime,
    ) -> CurrentAuthority | None:
        admission = await self.attempts.authorize(
            tx, current, attempt_id, body.device_id, body.lease_generation
        )
        settings, notice = admission.attempt.exam.policy.presentation_attack, disclosure(admission)
        if (
            choice_reason(row, admission) is not None
            or settings is None
            or notice is None
            or notice.approved_until is None
            or row.choice_recorded_at is None
            or body.device_id is None
        ):
            return None
        return CurrentAuthority(
            binding=ScopeBinding(
                institution_id=tx.principal.institution_id,
                student_id=admission.attempt.student_id,
                attempt_id=attempt_id,
                exam_id=admission.attempt.exam_id,
                exam_policy_version=admission.attempt.current_policy_version,
                device_id=body.device_id,
                lease_generation=admission.attempt.lease_generation,
                pad_policy_version=notice.version,
                pad_notice_version=notice.version,
                pad_notice_sha256=notice.notice_sha256,
                pad_choice_revision=row.choice_revision,
            ),
            actor_id=admission.actor_id,
            state=admission.attempt.effective_state.value,
            session_current=True,
            membership_current=True,
            student_current=True,
            lease_current=True,
            acknowledgement_current=admission.attempt.acknowledgement_current,
            valid_until=min(deadline, admission.deadline),
            policy=PadPolicy(
                enabled=settings.enabled,
                version=notice.version,
                notice_version=notice.version,
                notice_sha256=notice.notice_sha256,
                processing_basis_approval_sha256=settings.basis_sha256,
                approved_until=settings.approved_until,
            ),
            choice_purpose="presentation_attack_metadata",
            choice="ALLOW_PAD",
            choice_revision=row.choice_revision,
            choice_recorded_at=row.choice_recorded_at,
            choice_valid_until=min(notice.approved_until, admission.attempt.exam.end_at),
        )

    async def check(
        self,
        tx: AuthorizationTransaction,
        current: UserSession,
        admission: PadAdmission,
        body: PadCommand,
        row: ChoiceRow,
    ) -> str:
        blocked = choice_reason(row, admission)
        if blocked:
            return blocked
        at = now()
        deadline = min(admission.deadline, at + timedelta(seconds=10))
        if deadline <= at:
            return "REQUEST_EXPIRED"
        if row.dispatch_count >= MAX_CHECKS:
            return "HISTORY_LIMIT"
        if row.last_checked_at is not None:
            if at < row.last_checked_at:
                return "CLOCK_INVALID"
            if at < row.last_checked_at + timedelta(seconds=COOLDOWN_SECONDS):
                return "COOLDOWN"
        authority = await self.authority(tx, current, admission.attempt.id, body, row, deadline)
        if authority is None:
            return "PROCESSING_NOT_AUTHORIZED"
        request = PadRequest(
            request_id=uuid5(body.command_id, "pad-metadata"),
            binding=authority.binding,
            scheduled_at=at,
            deadline=deadline,
        )
        repo = self

        class Scope:
            async def current(self, work: PadRequest) -> CurrentAuthority | None:
                return await repo.authority(
                    tx, current, admission.attempt.id, body, row, work.deadline
                )

        # No provenance producer is configured. Permission, SFU grant intent and
        # client telemetry cannot be promoted into trusted source observations.
        result = await PadMetadataService(
            Scope(), CatalogModel(self.catalog, request.deadline)
        ).execute(request)
        row.dispatch_count += 1
        row.last_checked_at = at
        tx.session.add(
            CheckRow(
                id=request.request_id,
                institution_id=tx.principal.institution_id,
                attempt_id=admission.attempt.id,
                reason=result.reason,
                request_json=request.model_dump(mode="json"),
                created_at=at,
            )
        )
        return result.reason

    async def command(
        self, current: UserSession, attempt_id: UUID, body: PadCommand, request_id: UUID
    ) -> PadView:
        async with self.access.transaction(current, write=True) as tx:
            admission = await self.attempts.authorize(
                tx,
                current,
                attempt_id,
                body.device_id,
                body.lease_generation,
                require_live_lease=body.action == "CHECK",
            )
            row = await self.row(tx, attempt_id)
            digest = hashlib.sha256((str(attempt_id) + body.model_dump_json()).encode()).hexdigest()
            receipt = await tx.session.scalar(
                select(ReceiptRow).where(
                    ReceiptRow.institution_id == tx.principal.institution_id,
                    ReceiptRow.actor_id == tx.principal.id,
                    ReceiptRow.command_id == body.command_id,
                )
            )
            if receipt:
                if receipt.attempt_id != attempt_id or receipt.payload_sha256 != digest:
                    raise conflict()
                await record_pad_audit(
                    tx,
                    "pad.read",
                    attempt_id,
                    admission.attempt.exam_id,
                    admission.attempt.student_id,
                    request_id,
                )
                return await self.view(tx, admission, row)
            if body.expected_revision != (row.revision if row else 0):
                raise conflict()
            count = await tx.session.scalar(
                select(func.count())
                .select_from(ReceiptRow)
                .where(
                    ReceiptRow.institution_id == tx.principal.institution_id,
                    ReceiptRow.attempt_id == attempt_id,
                )
            )
            cap = 256 if body.action in {"DECLINE", "WITHDRAW"} else 254
            if (count or 0) >= cap:
                raise ApiError(
                    "PAD_RESOURCE_LIMIT", "PAD command budget reached; request assistance", 409
                )
            new = row is None
            if row is None:
                row = ChoiceRow(
                    institution_id=tx.principal.institution_id,
                    attempt_id=attempt_id,
                    exam_id=admission.attempt.exam_id,
                    student_id=admission.attempt.student_id,
                    revision=1,
                    choice_revision=0,
                    dispatch_count=0,
                )
            reason = None
            if body.action == "CHECK":
                reason = await self.check(tx, current, admission, body, row)
            else:
                notice = disclosure(admission)
                if body.action == "ALLOW_PAD":
                    if (
                        notice is None
                        or not notice.enabled
                        or not notice.processing_basis_recorded
                        or notice.approved_until is None
                        or notice.approved_until <= now()
                        or admission.attempt.exam.status != "published"
                        or now() >= admission.attempt.exam.end_at
                    ):
                        raise ApiError(
                            "PAD_BASIS_REQUIRED",
                            "PAD is unavailable; assistance remains available",
                            409,
                        )
                    if (
                        body.policy_version != notice.version
                        or body.notice_sha256 != notice.notice_sha256
                    ):
                        raise ApiError("PAD_NOTICE_CHANGED", "Review the current PAD notice", 409)
                row.choice = (
                    "ALLOW_PAD"
                    if body.action == "ALLOW_PAD"
                    else "ASSISTED"
                    if body.action == "CHOOSE_ASSISTED"
                    else "DECLINED"
                )
                row.choice_policy_version = notice.version if notice else None
                row.choice_notice_sha256 = notice.notice_sha256 if notice else None
                row.choice_revision = body.expected_revision + 1
                row.choice_recorded_at = now()
                row.withdrawn_at = now() if body.action == "WITHDRAW" else None
            row.revision = body.expected_revision + 1
            if new:
                tx.session.add(row)
            # One complete revision transition; never flush intermediate choice state.
            await tx.session.flush()
            tx.session.add(
                ReceiptRow(
                    institution_id=tx.principal.institution_id,
                    attempt_id=attempt_id,
                    actor_id=tx.principal.id,
                    command_id=body.command_id,
                    action=body.action,
                    payload_sha256=digest,
                    revision=row.revision,
                )
            )
            await record_pad_audit(
                tx,
                "pad.check" if body.action == "CHECK" else "pad.choice",
                attempt_id,
                admission.attempt.exam_id,
                admission.attempt.student_id,
                request_id,
            )
            return await self.view(tx, admission, row, reason)
