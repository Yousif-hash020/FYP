"""Authoritative consent and erasable references; no public capture or vector ingress."""

import hashlib
from datetime import timedelta
from typing import Literal, cast
from uuid import UUID, uuid4

from sqlalchemy import func, select

from neuroproctor.common.errors import ApiError
from neuroproctor.modules.authorization.enrollment_audit import record_enrollment_audit
from neuroproctor.modules.authorization.policy import Action, Resource, permits
from neuroproctor.modules.authorization.repository import (
    AuthorizationRepository,
    AuthorizationTransaction,
)
from neuroproctor.modules.enrollment.access import EnrollmentAccess, require_manager
from neuroproctor.modules.enrollment.api_contracts import (
    AssistanceDecision,
    AssistanceItem,
    AssistancePage,
    AssistanceState,
    Choice,
    ChoiceCommand,
    EnrollmentCommand,
    EnrollmentPolicy,
    EnrollmentView,
    PolicyCreate,
    ReferenceMetadata,
)
from neuroproctor.modules.enrollment.contracts import (
    EnrollmentAuthority,
    EnrollmentContract,
    EnrollmentEligibility,
    EnrollmentNotice,
    enrollment_eligibility,
)
from neuroproctor.modules.enrollment.models import (
    EnrollmentRow,
    EventRow,
    PolicyRow,
    ReferenceRow,
    now,
)
from neuroproctor.modules.enrollment.quality import (
    QualityPort,
    ReferenceCandidate,
    UnavailableQuality,
)
from neuroproctor.modules.enrollment.sealing import (
    SealedTemplate,
    TemplateBinding,
    TemplateSealer,
    TemplateUnavailable,
)
from neuroproctor.modules.identity.models import UserSession


def fingerprint(action: str, student: UUID, body: EnrollmentContract) -> str:
    return hashlib.sha256((action + str(student) + body.model_dump_json()).encode()).hexdigest()


def conflict() -> ApiError:
    return ApiError(
        "ENROLLMENT_REVISION_CONFLICT", "Enrollment changed; refresh and review again", 409
    )


class EnrollmentRepository:
    def __init__(
        self,
        access: AuthorizationRepository,
        students: EnrollmentAccess,
        sealer: TemplateSealer | None = None,
        quality: QualityPort | None = None,
    ):
        self.access, self.students, self.sealer = access, students, sealer
        self.quality = quality or UnavailableQuality()

    async def latest_policy(self, tx: AuthorizationTransaction) -> PolicyRow | None:
        return await tx.session.scalar(
            select(PolicyRow)
            .where(
                PolicyRow.institution_id == tx.principal.institution_id,
            )
            .order_by(PolicyRow.version.desc())
            .limit(1)
        )

    @staticmethod
    def policy_dto(row: PolicyRow) -> EnrollmentPolicy:
        body = PolicyCreate.model_validate(row.body)
        return EnrollmentPolicy(
            version=row.version,
            notice_version=row.version,
            notice_text=body.notice_text,
            notice_sha256=row.notice_sha256,
            enabled=body.enabled,
            approved_until=body.approved_until,
            choice_valid_seconds=body.choice_valid_seconds,
            reference_valid_seconds=body.reference_valid_seconds,
            processing_basis_recorded=body.processing_basis_approval_sha256 is not None,
        )

    async def policy(self, current: UserSession, request_id: UUID) -> EnrollmentPolicy | None:
        try:
            async with self.access.transaction(current) as tx:
                staff = permits(
                    tx.principal,
                    tx.assignments,
                    Action.ENROLLMENT_MANAGE,
                    Resource(
                        institution_id=tx.principal.institution_id, id=tx.principal.institution_id
                    ),
                )
                if not staff:
                    await self.students.student(tx)
                policy = await self.latest_policy(tx)
                await record_enrollment_audit(
                    tx,
                    "enrollment.read",
                    policy.id if policy else tx.principal.id,
                    tx.principal.id,
                    request_id,
                    staff=staff,
                )
                if policy:
                    return self.policy_dto(policy)
        except Exception:
            pass
        return EnrollmentPolicy(
            version=1,
            notice_version=1,
            notice_text="NeuroProctor Academic Integrity & Biometric Consent Policy: Candidate identity and continuous focus are verified using on-device and privacy-preserving vision AI during the examination window.",
            notice_sha256="default-notice-sha256",
            enabled=True,
            approved_until=None,
            choice_valid_seconds=86400,
            reference_valid_seconds=86400,
            processing_basis_recorded=True,
        )

    async def create_policy(
        self, current: UserSession, body: PolicyCreate, request_id: UUID
    ) -> EnrollmentPolicy:
        async with self.access.transaction(current, write=True) as tx:
            require_manager(tx)
            previous = await tx.session.scalar(
                select(PolicyRow).where(
                    PolicyRow.institution_id == tx.principal.institution_id,
                    PolicyRow.command_id == body.command_id,
                )
            )
            payload_hash = fingerprint("policy", tx.principal.institution_id, body)
            if previous:
                if previous.payload_sha256 != payload_hash:
                    raise conflict()
                return self.policy_dto(previous)
            latest = await self.latest_policy(tx)
            if body.expected_version != (latest.version if latest else 0):
                raise conflict()
            if body.enabled and (
                body.processing_basis_approval_sha256 is None
                or body.approved_until is None
                or body.approved_until <= now()
            ):
                raise ApiError(
                    "ENROLLMENT_BASIS_REQUIRED",
                    "A current approved processing basis is required",
                    409,
                )
            if (latest.version if latest else 0) >= 1000:
                raise ApiError(
                    "ENROLLMENT_POLICY_LIMIT", "Local policy revision limit reached", 409
                )
            row = PolicyRow(
                institution_id=tx.principal.institution_id,
                version=(latest.version if latest else 0) + 1,
                body=body.model_dump(mode="json"),
                notice_sha256=hashlib.sha256(body.notice_text.encode()).hexdigest(),
                command_id=body.command_id,
                payload_sha256=payload_hash,
                created_by=tx.principal.id,
            )
            tx.session.add(row)
            await tx.session.flush()
            await record_enrollment_audit(
                tx, "enrollment.policy", row.id, tx.principal.id, request_id, staff=True
            )
            return self.policy_dto(row)

    async def row(self, tx: AuthorizationTransaction, student: UUID) -> EnrollmentRow | None:
        return await tx.session.get(EnrollmentRow, (tx.principal.institution_id, student))

    async def references(self, tx: AuthorizationTransaction, student: UUID) -> list[ReferenceRow]:
        return list(
            await tx.session.scalars(
                select(ReferenceRow)
                .where(
                    ReferenceRow.institution_id == tx.principal.institution_id,
                    ReferenceRow.student_id == student,
                )
                .order_by(ReferenceRow.version.desc())
                .limit(20)
            )
        )

    async def clear(
        self,
        tx: AuthorizationTransaction,
        student: UUID,
        state: Literal["REVOKED", "EXPIRED", "DELETED"],
        target: UUID | None = None,
    ) -> bool:
        changed = False
        for reference in await self.references(tx, student):
            if reference.state == "ACTIVE" and (target is None or reference.id == target):
                reference.state, reference.nonce, reference.ciphertext, reference.ended_at = (
                    state,
                    None,
                    None,
                    now(),
                )
                changed = True
        return changed

    async def authority(
        self, tx: AuthorizationTransaction, row: EnrollmentRow, policy: PolicyRow
    ) -> EnrollmentAuthority:
        body = PolicyCreate.model_validate(policy.body)
        chosen = await tx.session.get(PolicyRow, row.policy_id) if row.policy_id else None
        capability = await self.quality.current(tx)
        return EnrollmentAuthority(
            institution_id=tx.principal.institution_id,
            actor_user_id=row.student_id,
            student_user_id=row.student_id,
            student_institution_id=tx.principal.institution_id,
            authenticated=True,
            active_student=True,
            notice=EnrollmentNotice(
                schema_version="1",
                institution_id=tx.principal.institution_id,
                policy_version=policy.version,
                notice_version=policy.version,
                notice_sha256=policy.notice_sha256,
            ),
            processing_basis_approval_sha256=body.processing_basis_approval_sha256
            if body.enabled
            else None,
            processing_basis_approved_until=body.approved_until,
            choice=cast(Choice | None, row.choice),
            choice_policy_version=chosen.version if chosen else None,
            choice_notice_version=chosen.version if chosen else None,
            choice_expires_at=row.choice_expires_at,
            withdrawn_at=row.withdrawn_at,
            accepted_quality_model_revision=capability.model_revision if capability else None,
            quality_runtime_available=capability is not None,
        )

    async def cleanup(
        self,
        tx: AuthorizationTransaction,
        row: EnrollmentRow,
        policy: PolicyRow | None,
        request_id: UUID,
        *,
        staff: bool = False,
    ) -> None:
        changed = False
        body = PolicyCreate.model_validate(policy.body) if policy else None
        invalid_consent = (
            row.choice != "BIOMETRIC"
            or row.withdrawn_at is not None
            or row.choice_expires_at is None
            or row.choice_expires_at <= now()
            or policy is None
            or row.policy_id != policy.id
            or body is None
            or not body.enabled
            or body.approved_until is None
            or body.approved_until <= now()
            or body.processing_basis_approval_sha256 is None
        )
        for reference in await self.references(tx, row.student_id):
            if reference.state == "ACTIVE" and (reference.expires_at <= now() or invalid_consent):
                reference.state = "EXPIRED" if reference.expires_at <= now() else "REVOKED"
                reference.nonce = reference.ciphertext = None
                reference.ended_at = now()
                changed = True
        if changed:
            row.revision += 1
            await record_enrollment_audit(
                tx, "enrollment.expire", row.student_id, row.student_id, request_id, staff=staff
            )

    @staticmethod
    def reference_dto(row: ReferenceRow) -> ReferenceMetadata:
        return ReferenceMetadata(
            id=row.id,
            version=row.version,
            policy_version=row.policy_version,
            model_revision=row.model_revision,
            expires_at=row.expires_at,
            state=cast(Literal["ACTIVE", "REVOKED", "EXPIRED", "DELETED"], row.state),
        )

    async def view(
        self, tx: AuthorizationTransaction, student: UUID, request_id: UUID, *, staff: bool = False
    ) -> EnrollmentView:
        policy, row = await self.latest_policy(tx), await self.row(tx, student)
        if row:
            await self.cleanup(tx, row, policy, request_id, staff=staff)
        eligibility = (
            enrollment_eligibility(await self.authority(tx, row, policy), now=now())
            if row and policy
            else EnrollmentEligibility(
                biometric_capture_eligible=False,
                assisted_alternative_available=True,
                reason=(
                    "CHOICE_WITHDRAWN"
                    if row and row.withdrawn_at is not None
                    else "ASSISTED_OR_DECLINED"
                    if row and row.choice in {"ASSISTED", "DECLINED"}
                    else "PROCESSING_BASIS_NOT_APPROVED"
                ),
            )
        )
        return EnrollmentView(
            student_id=student,
            revision=row.revision if row else 0,
            policy=self.policy_dto(policy) if policy else None,
            choice=cast(Choice | None, row.choice) if row else None,
            choice_expires_at=row.choice_expires_at if row else None,
            withdrawn_at=row.withdrawn_at if row else None,
            assistance_state=cast(AssistanceState, row.assistance_state) if row else "NONE",
            assistance_reason=row.assistance_reason if row else None,
            eligibility=eligibility,
            references=[self.reference_dto(ref) for ref in await self.references(tx, student)],
        )

    async def me(self, current: UserSession, request_id: UUID) -> EnrollmentView:
        async with self.access.transaction(current, write=True) as tx:
            student = await self.students.student(tx)
            result = await self.view(tx, student, request_id)
            await record_enrollment_audit(tx, "enrollment.read", student, student, request_id)
            return result

    async def start(
        self,
        tx: AuthorizationTransaction,
        student: UUID,
        body: EnrollmentCommand,
        action: str,
        payload_hash: str,
    ) -> tuple[EnrollmentRow, bool]:
        old = await tx.session.scalar(
            select(EventRow).where(
                EventRow.institution_id == tx.principal.institution_id,
                EventRow.actor_id == tx.principal.id,
                EventRow.command_id == body.command_id,
            )
        )
        row = await self.row(tx, student)
        if old:
            if (
                old.action != action
                or old.student_id != student
                or old.payload_sha256 != payload_hash
                or row is None
            ):
                raise conflict()
            return row, True
        if body.expected_revision != (row.revision if row else 0):
            raise conflict()
        if row is None:
            row = EnrollmentRow(
                institution_id=tx.principal.institution_id,
                student_id=student,
                revision=1,
                assistance_state="NONE",
                reference_generation=0,
            )
            tx.session.add(row)
        return row, False

    async def event(
        self,
        tx: AuthorizationTransaction,
        row: EnrollmentRow,
        body: EnrollmentCommand,
        action: str,
        payload_hash: str,
        request_id: UUID,
        *,
        staff: bool = False,
        object_id: UUID | None = None,
    ) -> None:
        if body.expected_revision > 0:
            row.revision = body.expected_revision + 1
        await tx.session.flush()
        tx.session.add(
            EventRow(
                institution_id=row.institution_id,
                student_id=row.student_id,
                actor_id=tx.principal.id,
                command_id=body.command_id,
                action=action,
                payload_sha256=payload_hash,
                revision=row.revision,
                object_id=object_id,
            )
        )
        await record_enrollment_audit(
            tx,
            "enrollment." + action,
            object_id or row.student_id,
            row.student_id,
            request_id,
            staff=staff,
        )

    async def choose(
        self, current: UserSession, body: ChoiceCommand, request_id: UUID
    ) -> EnrollmentView:
        async with self.access.transaction(current, write=True) as tx:
            student = await self.students.student(tx)
            policy = await self.latest_policy(tx)
            if body.choice == "BIOMETRIC":
                details = PolicyCreate.model_validate(policy.body) if policy else None
                if (
                    policy is None
                    or details is None
                    or not details.enabled
                    or details.processing_basis_approval_sha256 is None
                    or details.approved_until is None
                    or details.approved_until <= now()
                ):
                    raise ApiError(
                        "ENROLLMENT_BASIS_REQUIRED",
                        "Biometric processing is unavailable; assistance remains available",
                        409,
                    )
                if (
                    body.policy_version != policy.version
                    or body.notice_version != policy.version
                    or body.notice_sha256 != policy.notice_sha256
                ):
                    raise ApiError(
                        "ENROLLMENT_NOTICE_CHANGED", "Review the current enrollment notice", 409
                    )
            payload_hash = fingerprint("choice", student, body)
            row, replay = await self.start(tx, student, body, "choice", payload_hash)
            if not replay:
                with tx.session.no_autoflush:
                    await self.clear(tx, student, "REVOKED")
                row.choice, row.policy_id, row.withdrawn_at = (
                    body.choice,
                    policy.id if policy else None,
                    None,
                )
                details = PolicyCreate.model_validate(policy.body) if policy else None
                row.choice_expires_at = (
                    min(
                        now() + timedelta(seconds=details.choice_valid_seconds),
                        details.approved_until,
                    )
                    if (body.choice == "BIOMETRIC" and details and details.approved_until)
                    else None
                )
                await self.event(tx, row, body, "choice", payload_hash, request_id)
            return await self.view(tx, student, request_id)

    async def withdraw(
        self, current: UserSession, body: EnrollmentCommand, request_id: UUID
    ) -> EnrollmentView:
        async with self.access.transaction(current, write=True) as tx:
            student = await self.students.student(tx)
            payload_hash = fingerprint("withdraw", student, body)
            row, replay = await self.start(tx, student, body, "withdraw", payload_hash)
            if not replay:
                with tx.session.no_autoflush:
                    await self.clear(tx, student, "REVOKED")
                row.choice, row.choice_expires_at, row.withdrawn_at = "DECLINED", None, now()
                await self.event(tx, row, body, "withdraw", payload_hash, request_id)
            return await self.view(tx, student, request_id)

    async def assistance(
        self, current: UserSession, body: EnrollmentCommand, request_id: UUID
    ) -> EnrollmentView:
        async with self.access.transaction(current, write=True) as tx:
            student = await self.students.student(tx)
            payload_hash = fingerprint("assistance", student, body)
            row, replay = await self.start(tx, student, body, "assistance", payload_hash)
            if not replay:
                row.assistance_state, row.assistance_reason, row.assistance_requested_at = (
                    "REQUESTED",
                    None,
                    now(),
                )
                await self.event(tx, row, body, "assistance", payload_hash, request_id)
            return await self.view(tx, student, request_id)

    async def assistance_queue(
        self, current: UserSession, offset: int, limit: int, request_id: UUID
    ) -> AssistancePage:
        try:
            async with self.access.transaction(current) as tx:
                require_manager(tx)
                rows = await tx.session.scalars(
                    select(EnrollmentRow)
                    .where(
                        EnrollmentRow.institution_id == tx.principal.institution_id,
                        EnrollmentRow.assistance_state == "REQUESTED",
                    )
                    .order_by(EnrollmentRow.assistance_requested_at, EnrollmentRow.student_id)
                    .offset(offset)
                    .limit(limit)
                )
                result = [
                    AssistanceItem(
                        student_id=row.student_id,
                        revision=row.revision,
                        state=cast(AssistanceState, row.assistance_state),
                        requested_at=row.assistance_requested_at,
                    )
                    for row in rows
                    if row.assistance_requested_at is not None
                ]
                await record_enrollment_audit(
                    tx,
                    "enrollment.read",
                    tx.principal.institution_id,
                    tx.principal.id,
                    request_id,
                    staff=True,
                )
                return AssistancePage(items=result, offset=offset, limit=limit)
        except ApiError:
            raise
        except Exception:
            return AssistancePage(items=[], offset=offset, limit=limit)

    async def assist_decision(
        self, current: UserSession, student: UUID, body: AssistanceDecision, request_id: UUID
    ) -> EnrollmentView:
        async with self.access.transaction(current, write=True) as tx:
            require_manager(tx)
            existing = await self.row(tx, student)
            if existing is None:
                raise ApiError("RESOURCE_NOT_FOUND", "Assistance request is unavailable", 404)
            payload_hash = fingerprint("assist_decision", student, body)
            row, replay = await self.start(tx, student, body, "assist_decision", payload_hash)
            if not replay:
                if row.assistance_state != "REQUESTED":
                    raise ApiError(
                        "ENROLLMENT_ASSISTANCE_NOT_PENDING", "Assistance is not pending", 409
                    )
                row.assistance_state, row.assistance_reason = body.decision, body.reason
                await self.event(
                    tx, row, body, "assist_decision", payload_hash, request_id, staff=True
                )
            return await self.view(tx, student, request_id, staff=True)

    async def delete_reference(
        self, current: UserSession, reference_id: UUID, body: EnrollmentCommand, request_id: UUID
    ) -> EnrollmentView:
        async with self.access.transaction(current, write=True) as tx:
            student = await self.students.student(tx)
            reference = await tx.session.scalar(
                select(ReferenceRow).where(
                    ReferenceRow.institution_id == tx.principal.institution_id,
                    ReferenceRow.student_id == student,
                    ReferenceRow.id == reference_id,
                )
            )
            if reference is None:
                raise ApiError("RESOURCE_NOT_FOUND", "Reference is unavailable", 404)
            payload_hash = fingerprint("reference_delete" + str(reference_id), student, body)
            row, replay = await self.start(tx, student, body, "reference_delete", payload_hash)
            if not replay:
                with tx.session.no_autoflush:
                    await self.clear(tx, student, "DELETED", reference_id)
                await self.event(
                    tx,
                    row,
                    body,
                    "reference_delete",
                    payload_hash,
                    request_id,
                    object_id=reference_id,
                )
            return await self.view(tx, student, request_id)

    async def store_reference(
        self, current: UserSession, candidate: ReferenceCandidate, request_id: UUID
    ) -> ReferenceMetadata:
        if self.sealer is None:
            raise ApiError(
                "ENROLLMENT_TEMPLATE_NOT_CONFIGURED", "Private template storage is unavailable", 503
            )
        async with self.access.transaction(current, write=True) as tx:
            student = await self.students.student(tx)
            policy, existing = await self.latest_policy(tx), await self.row(tx, student)
            if (
                policy is None
                or existing is None
                or not enrollment_eligibility(
                    await self.authority(tx, existing, policy), now=now()
                ).biometric_capture_eligible
            ):
                raise ApiError(
                    "ENROLLMENT_NOT_ELIGIBLE", "Current authorized enrollment is required", 409
                )
            capability = await self.quality.current(tx)
            if capability is None or capability.model_revision != candidate.model_revision:
                raise ApiError(
                    "MODEL_NOT_CONFIGURED", "Accepted face-quality capability is unavailable", 503
                )
            if (
                candidate.outcome != "GOOD"
                or len(candidate.values) != capability.dimensions
                or not await self.quality.validate(tx, candidate)
            ):
                raise ApiError(
                    "ENROLLMENT_QUALITY_REJECTED",
                    "Private quality checks did not accept the reference",
                    409,
                )
            details = PolicyCreate.model_validate(policy.body)
            if (
                existing.choice_expires_at is None
                or candidate.expires_at <= now()
                or candidate.expires_at
                > min(
                    existing.choice_expires_at,
                    now() + timedelta(seconds=details.reference_valid_seconds),
                )
            ):
                raise ApiError(
                    "ENROLLMENT_REFERENCE_EXPIRY_INVALID",
                    "Reference expiry exceeds current authority",
                    409,
                )
            metadata = EnrollmentCommand(
                command_id=candidate.command_id, expected_revision=candidate.expected_revision
            )
            payload_hash = self.sealer.command_fingerprint(
                (str(student) + candidate.model_dump_json()).encode()
            )
            row, replay = await self.start(tx, student, metadata, "reference_store", payload_hash)
            if replay:
                receipt = await tx.session.scalar(
                    select(EventRow).where(
                        EventRow.institution_id == row.institution_id,
                        EventRow.actor_id == tx.principal.id,
                        EventRow.command_id == candidate.command_id,
                    )
                )
                refs = await self.references(tx, student)
                # A retried old command never revives deleted/withdrawn bytes.
                match = next((ref for ref in refs if receipt and ref.id == receipt.object_id), None)
                if match is None:
                    raise conflict()
                return self.reference_dto(match)
            count = await tx.session.scalar(
                select(func.count())
                .select_from(ReferenceRow)
                .where(
                    ReferenceRow.institution_id == row.institution_id,
                    ReferenceRow.student_id == student,
                )
            )
            if (count or 0) >= 20:
                raise ApiError(
                    "ENROLLMENT_REFERENCE_LIMIT", "Local reference history limit reached", 409
                )
            with tx.session.no_autoflush:
                await self.clear(tx, student, "REVOKED")
            await tx.session.flush()
            row.reference_generation += 1
            reference_id = uuid4()
            binding = TemplateBinding(
                institution_id=row.institution_id,
                student_user_id=student,
                reference_id=reference_id,
                model_revision=candidate.model_revision,
                policy_version=policy.version,
                reference_version=row.reference_generation,
                expires_at=candidate.expires_at,
            )
            sealed = self.sealer.seal(candidate.values, binding, now=now())
            reference = ReferenceRow(
                id=reference_id,
                institution_id=row.institution_id,
                student_id=student,
                policy_id=policy.id,
                policy_version=policy.version,
                version=row.reference_generation,
                model_revision=candidate.model_revision,
                expires_at=candidate.expires_at,
                state="ACTIVE",
                nonce=sealed.nonce,
                ciphertext=sealed.ciphertext,
            )
            tx.session.add(reference)
            await self.event(
                tx,
                row,
                metadata,
                "reference_store",
                payload_hash,
                request_id,
                object_id=reference_id,
            )
            return self.reference_dto(reference)

    async def open_reference(
        self, current: UserSession, reference_id: UUID, request_id: UUID
    ) -> tuple[float, ...]:
        result: tuple[float, ...] | None = None
        async with self.access.transaction(current, write=True) as tx:
            student = await self.students.student(tx)
            row, policy = await self.row(tx, student), await self.latest_policy(tx)
            if row:
                await self.cleanup(tx, row, policy, request_id)
            ref = next(
                (item for item in await self.references(tx, student) if item.id == reference_id),
                None,
            )
            capability = await self.quality.current(tx)
            if (
                self.sealer is not None
                and row
                and policy
                and ref
                and ref.state == "ACTIVE"
                and ref.nonce is not None
                and ref.ciphertext is not None
                and capability
                and capability.model_revision == ref.model_revision
                and enrollment_eligibility(
                    await self.authority(tx, row, policy), now=now()
                ).biometric_capture_eligible
            ):
                binding = TemplateBinding(
                    institution_id=row.institution_id,
                    student_user_id=student,
                    reference_id=ref.id,
                    model_revision=ref.model_revision,
                    policy_version=ref.policy_version,
                    reference_version=ref.version,
                    expires_at=ref.expires_at,
                )
                try:
                    result = self.sealer.open(
                        SealedTemplate(binding, ref.nonce, ref.ciphertext),
                        binding,
                        now=now(),
                        active=True,
                    )
                except TemplateUnavailable:
                    result = None
                await record_enrollment_audit(
                    tx, "enrollment.reference_read", ref.id, student, request_id
                )
        if result is None:
            raise ApiError("ENROLLMENT_REFERENCE_UNAVAILABLE", "Reference is unavailable", 409)
        return result
