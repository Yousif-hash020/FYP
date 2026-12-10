"""Enrollment-owned consent/reference metadata; no sessions, templates or runtime access."""

import hashlib
from dataclasses import dataclass
from datetime import datetime
from typing import Protocol
from uuid import UUID

from pydantic import ValidationError
from sqlalchemy import select

from neuroproctor.common.errors import ApiError
from neuroproctor.modules.authorization.enrollment_audit import record_enrollment_audit
from neuroproctor.modules.authorization.repository import AuthorizationTransaction
from neuroproctor.modules.enrollment.api_contracts import PolicyCreate
from neuroproctor.modules.enrollment.models import EnrollmentRow, PolicyRow, ReferenceRow, now
from neuroproctor.modules.enrollment.repository import EnrollmentRepository


@dataclass(frozen=True)
class EnrollmentConsentSnapshot:
    revision: int
    policy_version: int | None
    eligible: bool
    expires_at: datetime | None


@dataclass(frozen=True)
class EnrollmentReferenceSnapshot:
    institution_id: UUID
    student_id: UUID
    id: UUID
    version: int
    model_revision: UUID
    policy_version: int
    enrollment_revision: int
    expires_at: datetime


class EnrollmentVerificationAccess(Protocol):
    async def consent(
        self, tx: AuthorizationTransaction, student_id: UUID, request_id: UUID
    ) -> EnrollmentConsentSnapshot: ...

    async def reference(
        self,
        tx: AuthorizationTransaction,
        student_id: UUID,
        model_revision: UUID,
        request_id: UUID,
    ) -> EnrollmentReferenceSnapshot | None: ...


class SQLEnrollmentVerificationAccess:
    def __init__(self, repo: EnrollmentRepository):
        self.repo = repo

    async def _rows(
        self, tx: AuthorizationTransaction, student_id: UUID
    ) -> tuple[EnrollmentRow | None, PolicyRow | None]:
        if await self.repo.students.student(tx) != student_id or tx.principal.id != student_id:
            raise ApiError("AUTHORIZATION_DENIED", "Access is not permitted", 403)
        return await self.repo.row(tx, student_id), await self.repo.latest_policy(tx)

    @staticmethod
    def _consent(
        row: EnrollmentRow | None, policy: PolicyRow | None, at: datetime
    ) -> EnrollmentConsentSnapshot:
        unavailable = EnrollmentConsentSnapshot(
            revision=row.revision if row else 0,
            policy_version=policy.version if policy else None,
            eligible=False,
            expires_at=None,
        )
        if row is None or policy is None:
            return unavailable
        try:
            body = PolicyCreate.model_validate(policy.body)
        except ValidationError:
            return unavailable
        if (
            row.institution_id != policy.institution_id
            or row.choice != "BIOMETRIC"
            or row.withdrawn_at is not None
            or row.policy_id != policy.id
            or row.choice_expires_at is None
            or row.choice_expires_at <= at
            or not body.enabled
            or body.processing_basis_approval_sha256 is None
            or body.approved_until is None
            or body.approved_until <= at
            or policy.notice_sha256 != hashlib.sha256(body.notice_text.encode()).hexdigest()
        ):
            return unavailable
        return EnrollmentConsentSnapshot(
            revision=row.revision,
            policy_version=policy.version,
            eligible=True,
            expires_at=min(row.choice_expires_at, body.approved_until),
        )

    async def consent(
        self, tx: AuthorizationTransaction, student_id: UUID, request_id: UUID
    ) -> EnrollmentConsentSnapshot:
        row, policy = await self._rows(tx, student_id)
        snapshot = self._consent(row, policy, now())
        await record_enrollment_audit(
            tx, "enrollment.read", policy.id if policy else student_id, student_id, request_id
        )
        return snapshot

    async def reference(
        self,
        tx: AuthorizationTransaction,
        student_id: UUID,
        model_revision: UUID,
        request_id: UUID,
    ) -> EnrollmentReferenceSnapshot | None:
        """Caller resolves an accepted model first; this lookup never selects encrypted bytes."""
        row, policy = await self._rows(tx, student_id)
        consent = self._consent(row, policy, now())
        snapshot: EnrollmentReferenceSnapshot | None = None
        if consent.eligible and row is not None and policy is not None:
            metadata = (
                await tx.session.execute(
                    select(
                        ReferenceRow.institution_id,
                        ReferenceRow.student_id,
                        ReferenceRow.id,
                        ReferenceRow.version,
                        ReferenceRow.model_revision,
                        ReferenceRow.policy_version,
                        ReferenceRow.expires_at,
                    ).where(
                        ReferenceRow.institution_id == tx.principal.institution_id,
                        ReferenceRow.student_id == student_id,
                        ReferenceRow.policy_id == policy.id,
                        ReferenceRow.policy_version == policy.version,
                        ReferenceRow.version == row.reference_generation,
                        ReferenceRow.model_revision == model_revision,
                        ReferenceRow.state == "ACTIVE",
                        ReferenceRow.ended_at.is_(None),
                        ReferenceRow.expires_at > now(),
                        ReferenceRow.nonce.is_not(None),
                        ReferenceRow.ciphertext.is_not(None),
                    )
                )
            ).one_or_none()
            at = now()
            if (
                metadata is not None
                and consent.expires_at is not None
                and consent.expires_at > at
                and metadata.expires_at > at
            ):
                institution, student, ref_id, version, model, policy_version, expires = metadata
                snapshot = EnrollmentReferenceSnapshot(
                    institution_id=institution,
                    student_id=student,
                    id=ref_id,
                    version=version,
                    model_revision=model,
                    policy_version=policy_version,
                    enrollment_revision=consent.revision,
                    expires_at=expires,
                )
        await record_enrollment_audit(
            tx, "enrollment.read", snapshot.id if snapshot else student_id, student_id, request_id
        )
        return snapshot
