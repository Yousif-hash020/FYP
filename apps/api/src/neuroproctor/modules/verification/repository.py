"""Atomic participant choices, durable scheduling and honest unavailable check results."""

import hashlib
from datetime import UTC, datetime, timedelta
from typing import cast
from uuid import UUID, uuid5

from pydantic import ValidationError
from sqlalchemy import func, select

from neuroproctor.common.errors import ApiError
from neuroproctor.modules.analysis.repository import SQLAcceptedModelCatalog
from neuroproctor.modules.attempts.verification_access import (
    AttemptVerificationAccess,
    VerificationAdmission,
)
from neuroproctor.modules.authorization.repository import (
    AuthorizationRepository,
    AuthorizationTransaction,
)
from neuroproctor.modules.authorization.verification_audit import record_verification_audit
from neuroproctor.modules.enrollment.verification_access import EnrollmentVerificationAccess
from neuroproctor.modules.identity.models import UserSession
from neuroproctor.modules.verification.api_contracts import (
    CheckMetadata,
    Choice,
    VerificationCommand,
    VerificationDisclosure,
    VerificationView,
)
from neuroproctor.modules.verification.contracts import (
    CurrentAuthority,
    ReferenceDescriptor,
    RuntimeAvailability,
    ScopeBinding,
    VerificationPolicy,
    VerificationRequest,
    VerificationScope,
    VerificationTrigger,
)
from neuroproctor.modules.verification.models import CheckRow, ReceiptRow, ScheduleRow, now
from neuroproctor.modules.verification.ports import UnavailableRuntime
from neuroproctor.modules.verification.scheduling import MAX_HISTORY, ScheduleState, complete, plan
from neuroproctor.modules.verification.service import VerificationService


def conflict() -> ApiError:
    return ApiError(
        "VERIFICATION_REVISION_CONFLICT", "Verification choice changed; refresh and review", 409
    )


def disclosure(admission: VerificationAdmission) -> VerificationDisclosure | None:
    settings = admission.attempt.exam.policy.verification
    if settings is None:
        return None
    return VerificationDisclosure(
        version=admission.attempt.current_policy_version,
        notice_text=settings.notice_text,
        notice_sha256=hashlib.sha256(settings.notice_text.encode()).hexdigest(),
        enabled=settings.enabled,
        approved_until=settings.approved_until,
        processing_basis_recorded=settings.basis_sha256 is not None,
    )


def choice_reason(row: ScheduleRow | None, admission: VerificationAdmission) -> str | None:
    notice = disclosure(admission)
    if row and (row.withdrawn_at is not None or row.choice in {"ASSISTED", "DECLINED"}):
        return "ASSISTED_OR_DECLINED"
    if (
        admission.attempt.exam.status != "published"
        or admission.attempt.effective_state.value
        not in {
            "CHECK_IN",
            "READY",
            "ACTIVE",
        }
    ):
        return "ATTEMPT_NOT_ACTIVE"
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
        or row.choice != "BIOMETRIC"
        or row.choice_policy_version != notice.version
        or row.choice_notice_sha256 != notice.notice_sha256
    ):
        return "CHOICE_REQUIRED"
    if admission.attempt.path != "standard":
        return "ASSISTED_OR_DECLINED"
    return None


class CatalogRuntime(UnavailableRuntime):
    """Registry metadata alone never supplies an executable biometric runtime."""

    def __init__(self, catalog: SQLAcceptedModelCatalog | None):
        self.catalog = catalog

    async def current(self, authority: CurrentAuthority) -> RuntimeAvailability:
        model = (
            (
                await self.catalog.accepted_model_revision(
                    institution_id=authority.scope.binding.institution_id, task="face_verification"
                )
            )
            if self.catalog
            else None
        )
        return RuntimeAvailability(model_revision=model, runtime_available=False)


class VerificationRepository:
    def __init__(
        self,
        access: AuthorizationRepository,
        attempts: AttemptVerificationAccess,
        enrollment: EnrollmentVerificationAccess,
        catalog: SQLAcceptedModelCatalog | None = None,
    ):
        self.access, self.attempts, self.enrollment, self.catalog = (
            access,
            attempts,
            enrollment,
            catalog,
        )

    async def row(self, tx: AuthorizationTransaction, attempt_id: UUID) -> ScheduleRow | None:
        return await tx.session.get(ScheduleRow, (tx.principal.institution_id, attempt_id))

    async def checks(self, tx: AuthorizationTransaction, attempt_id: UUID) -> list[CheckRow]:
        return list(
            await tx.session.scalars(
                select(CheckRow)
                .where(
                    CheckRow.institution_id == tx.principal.institution_id,
                    CheckRow.attempt_id == attempt_id,
                )
                .order_by(CheckRow.created_at.desc(), CheckRow.id)
                .limit(MAX_HISTORY)
            )
        )

    async def view(
        self,
        tx: AuthorizationTransaction,
        admission: VerificationAdmission,
        row: ScheduleRow | None,
        request_id: UUID,
        reason: str | None = None,
    ) -> VerificationView:
        records = await self.checks(tx, admission.attempt.id)
        current_reason = choice_reason(row, admission)
        if current_reason is None:
            consent = await self.enrollment.consent(tx, admission.attempt.student_id, request_id)
            if not consent.eligible:
                current_reason = "ENROLLMENT_REQUIRED"
        return VerificationView(
            attempt_id=admission.attempt.id,
            revision=row.revision if row else 0,
            choice=cast(Choice | None, row.choice) if row else None,
            choice_policy_version=row.choice_policy_version if row else None,
            withdrawn_at=row.withdrawn_at if row else None,
            policy=disclosure(admission),
            reason=current_reason or reason or (records[0].reason if records else "NOT_CHECKED"),
            dispatch_count=row.dispatch_count if row else 0,
            recent_checks=[
                CheckMetadata(
                    id=item.id, kind=item.kind, reason=item.reason, created_at=item.created_at
                )
                for item in records[:5]
            ],
        )

    async def read(
        self, current: UserSession, attempt_id: UUID, request_id: UUID
    ) -> VerificationView:
        async with self.access.transaction(current) as tx:
            admission = await self.attempts.authorize(
                tx, current, attempt_id, None, None, require_live_lease=False
            )
            row = await self.row(tx, attempt_id)
            await record_verification_audit(
                tx,
                "verification.read",
                attempt_id,
                admission.attempt.exam_id,
                admission.attempt.student_id,
                request_id,
            )
            return await self.view(tx, admission, row, request_id)

    async def authority(
        self,
        tx: AuthorizationTransaction,
        current: UserSession,
        attempt_id: UUID,
        body: VerificationCommand,
        row: ScheduleRow,
        request_id: UUID,
    ) -> CurrentAuthority | None:
        admission = await self.attempts.authorize(
            tx, current, attempt_id, body.device_id, body.lease_generation
        )
        if choice_reason(row, admission) is not None:
            return None
        consent = await self.enrollment.consent(tx, admission.attempt.student_id, request_id)
        settings, notice = admission.attempt.exam.policy.verification, disclosure(admission)
        if not consent.eligible or consent.expires_at is None or settings is None or notice is None:
            return None
        return CurrentAuthority(
            scope=VerificationScope(
                binding=ScopeBinding(
                    institution_id=tx.principal.institution_id,
                    attempt_id=attempt_id,
                    exam_id=admission.attempt.exam_id,
                    student_id=admission.attempt.student_id,
                    exam_policy_version=admission.attempt.current_policy_version,
                    policy_version=notice.version,
                    notice_version=notice.version,
                    notice_sha256=notice.notice_sha256,
                    lease_generation=admission.attempt.lease_generation,
                    enrollment_revision=consent.revision,
                    verification_choice_revision=row.choice_revision,
                ),
                actor_id=admission.actor_id,
                state=admission.attempt.effective_state.value,
                acknowledgement_current=admission.attempt.acknowledgement_current,
                valid_until=min(admission.deadline, consent.expires_at),
                connection_generation=admission.reconnect_generation,
            ),
            policy=VerificationPolicy(
                version=notice.version,
                notice_version=notice.version,
                notice_sha256=notice.notice_sha256,
                enabled=settings.enabled,
                processing_basis_approval_sha256=settings.basis_sha256,
                approved_until=settings.approved_until,
                cadence_seconds=settings.cadence_seconds,
                cooldown_seconds=settings.cooldown_seconds,
                max_attempts=settings.max_attempts,
                request_ttl_seconds=settings.request_ttl_seconds,
            ),
        )

    def trigger(
        self,
        admission: VerificationAdmission,
        authority: CurrentAuthority,
        history: ScheduleState,
        records: list[CheckRow],
        at: datetime,
    ) -> VerificationTrigger:
        seen = {
            VerificationRequest.model_validate(item.request_json).trigger.id for item in records
        }
        kind: str = "CADENCE"
        anchor = at
        origin = f"cadence:{int(at.timestamp()) // authority.policy.cadence_seconds}"
        if admission.attempt.effective_state.value in {"CHECK_IN", "READY"}:
            kind, origin = "PRE_EXAM", "pre-exam"
        elif (
            admission.staff_request_id
            and uuid5(admission.staff_request_id, "verification") not in seen
        ):
            kind, origin = "STAFF_REQUEST", "staff"
        elif admission.reconnect_id and uuid5(admission.reconnect_id, "verification") not in seen:
            kind, origin = "RECONNECT", "reconnect"
        trigger_id = (
            uuid5(admission.staff_request_id, "verification")
            if kind == "STAFF_REQUEST" and admission.staff_request_id
            else uuid5(admission.reconnect_id, "verification")
            if kind == "RECONNECT" and admission.reconnect_id
            else uuid5(admission.attempt.id, origin)
        )
        previous = next(
            (
                item.request.trigger
                for item in history.history
                if item.request.trigger.id == trigger_id
            ),
            None,
        )
        if previous:
            return previous
        if kind == "CADENCE":
            anchor = datetime.fromtimestamp(
                (int(at.timestamp()) // authority.policy.cadence_seconds)
                * authority.policy.cadence_seconds,
                UTC,
            )
        expires = min(anchor + timedelta(hours=1), admission.attempt.exam.end_at)
        if kind == "STAFF_REQUEST" and admission.staff_expires_at:
            expires = min(expires, admission.staff_expires_at)
        return VerificationTrigger(
            id=trigger_id,
            kind=kind,
            created_at=anchor,
            expires_at=expires,
            staff_request_id=admission.staff_request_id if kind == "STAFF_REQUEST" else None,
            reconnect_generation=admission.reconnect_generation if kind == "RECONNECT" else None,
        )

    async def check(
        self,
        tx: AuthorizationTransaction,
        current: UserSession,
        admission: VerificationAdmission,
        body: VerificationCommand,
        row: ScheduleRow,
        request_id: UUID,
    ) -> str:
        blocked = choice_reason(row, admission)
        if blocked:
            return blocked
        authority = await self.authority(tx, current, admission.attempt.id, body, row, request_id)
        if authority is None:
            return "ENROLLMENT_REQUIRED"
        try:
            history = (
                ScheduleState.model_validate(row.body)
                if row.body
                else ScheduleState(binding=authority.scope.binding)
            )
        except ValidationError:
            raise ApiError(
                "VERIFICATION_STATE_UNAVAILABLE", "Verification schedule requires supervision", 503
            ) from None
        if history.binding != authority.scope.binding:
            history = ScheduleState(binding=authority.scope.binding)
        records = await self.checks(tx, admission.attempt.id)
        at = now()
        if at >= authority.scope.valid_until:
            return "REQUEST_EXPIRED"
        if (
            admission.staff_request_id is not None
            and admission.staff_expires_at is not None
            and admission.staff_expires_at <= at
        ):
            return "TRIGGER_INVALID"
        if row.dispatch_count >= MAX_HISTORY:
            return "HISTORY_LIMIT"
        if records and at < records[0].created_at:
            return "CLOCK_INVALID"
        if records and at < records[0].created_at + timedelta(
            seconds=authority.policy.cooldown_seconds
        ):
            return "COOLDOWN"
        trigger = self.trigger(admission, authority, history, records, at)
        if (
            records
            and trigger.kind == "CADENCE"
            and at < records[0].created_at + timedelta(seconds=authority.policy.cadence_seconds)
        ):
            return "NOT_DUE"
        decision = plan(authority, history, trigger, at=at)
        if decision.request is None:
            row.body = decision.state.model_dump(mode="json")
            return decision.reason
        repo = self

        class Scope:
            async def current(self, work: VerificationRequest) -> CurrentAuthority | None:
                del work
                return await repo.authority(
                    tx, current, admission.attempt.id, body, row, request_id
                )

        class References:
            async def current(
                self, current_authority: CurrentAuthority, work: VerificationRequest
            ) -> ReferenceDescriptor | None:
                if work.binding.model_revision is None:
                    return None
                snapshot = await repo.enrollment.reference(
                    tx,
                    current_authority.scope.binding.student_id,
                    work.binding.model_revision,
                    request_id,
                )
                return (
                    ReferenceDescriptor(
                        institution_id=snapshot.institution_id,
                        student_id=snapshot.student_id,
                        id=snapshot.id,
                        version=snapshot.version,
                        model_revision=snapshot.model_revision,
                        enrollment_policy_version=snapshot.policy_version,
                        enrollment_revision=snapshot.enrollment_revision,
                        expires_at=snapshot.expires_at,
                    )
                    if snapshot
                    else None
                )

        result = await VerificationService(
            Scope(), References(), CatalogRuntime(self.catalog)
        ).execute(decision.request)
        try:
            finished = complete(
                decision.state, decision.request.request_id, at=now(), retryable=False
            )
        except ValueError:
            return "CLOCK_INVALID"
        row.body = finished.model_dump(mode="json")
        row.dispatch_count += 1
        tx.session.add(
            CheckRow(
                id=decision.request.request_id,
                institution_id=tx.principal.institution_id,
                attempt_id=admission.attempt.id,
                kind=trigger.kind,
                reason=result.reason,
                request_json=decision.request.model_dump(mode="json"),
            )
        )
        return result.reason

    async def command(
        self, current: UserSession, attempt_id: UUID, body: VerificationCommand, request_id: UUID
    ) -> VerificationView:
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
                await record_verification_audit(
                    tx,
                    "verification.read",
                    attempt_id,
                    admission.attempt.exam_id,
                    admission.attempt.student_id,
                    request_id,
                )
                return await self.view(tx, admission, row, request_id)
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
            cap = 256 if body.action in {"DECLINE", "WITHDRAW", "CHOOSE_ASSISTED"} else 254
            if (count or 0) >= cap:
                raise ApiError(
                    "VERIFICATION_RESOURCE_LIMIT",
                    "Verification command budget reached; request assistance",
                    409,
                )
            if row is None:
                row = ScheduleRow(
                    institution_id=tx.principal.institution_id,
                    attempt_id=attempt_id,
                    exam_id=admission.attempt.exam_id,
                    student_id=admission.attempt.student_id,
                    revision=1,
                    choice_revision=0,
                    dispatch_count=0,
                )
                tx.session.add(row)
            reason = None
            if body.action == "CHECK":
                reason = await self.check(tx, current, admission, body, row, request_id)
            else:
                notice = disclosure(admission)
                if body.action == "CHOOSE_BIOMETRIC":
                    if (
                        notice is None
                        or not notice.enabled
                        or not notice.processing_basis_recorded
                        or notice.approved_until is None
                        or notice.approved_until <= now()
                        or now() >= admission.attempt.exam.end_at
                    ):
                        raise ApiError(
                            "VERIFICATION_BASIS_REQUIRED",
                            "Biometric verification is unavailable; assistance remains available",
                            409,
                        )
                    if (
                        body.policy_version != notice.version
                        or body.notice_sha256 != notice.notice_sha256
                    ):
                        raise ApiError(
                            "VERIFICATION_NOTICE_CHANGED",
                            "Review the current verification notice",
                            409,
                        )
                row.choice = (
                    "BIOMETRIC"
                    if body.action == "CHOOSE_BIOMETRIC"
                    else "ASSISTED"
                    if body.action == "CHOOSE_ASSISTED"
                    else "DECLINED"
                )
                row.choice_policy_version = notice.version if notice else None
                row.choice_notice_sha256 = notice.notice_sha256 if notice else None
                row.choice_revision = body.expected_revision + 1
                row.withdrawn_at = now() if body.action == "WITHDRAW" else None
                row.body = None
            # Avoid autoflush of partial updates: the guard requires one revision per command.
            if body.expected_revision > 0:
                row.revision = body.expected_revision + 1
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
            await record_verification_audit(
                tx,
                "verification.check" if body.action == "CHECK" else "verification.choice",
                attempt_id,
                admission.attempt.exam_id,
                admission.attempt.student_id,
                request_id,
            )
            return await self.view(tx, admission, row, request_id, reason)
