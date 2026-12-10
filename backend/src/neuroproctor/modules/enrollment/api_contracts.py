"""Enrollment metadata only. Raw capture, vectors and server approvals are not public inputs."""

from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import AwareDatetime, Field

from neuroproctor.modules.enrollment.contracts import EnrollmentContract, EnrollmentEligibility

Digest = str
Choice = Literal["BIOMETRIC", "ASSISTED", "DECLINED"]
AssistanceState = Literal["NONE", "REQUESTED", "APPROVED", "DECLINED"]


class PolicyCreate(EnrollmentContract):
    command_id: UUID
    expected_version: int = Field(strict=True, ge=0)
    notice_text: str = Field(min_length=20, max_length=4000)
    enabled: bool = Field(default=False, strict=True)
    processing_basis_approval_sha256: str | None = Field(default=None, pattern=r"^[0-9a-f]{64}$")
    approved_until: AwareDatetime | None = None
    choice_valid_seconds: int = Field(default=86400, strict=True, ge=60, le=2_592_000)
    reference_valid_seconds: int = Field(default=604800, strict=True, ge=60, le=2_592_000)


class EnrollmentPolicy(EnrollmentContract):
    version: int
    notice_version: int
    notice_text: str
    notice_sha256: str
    enabled: bool
    approved_until: datetime | None
    choice_valid_seconds: int
    reference_valid_seconds: int
    processing_basis_recorded: bool
    approval_status: Literal["DECLARED_BY_INSTITUTION_NOT_LEGAL_VERIFICATION"] = (
        "DECLARED_BY_INSTITUTION_NOT_LEGAL_VERIFICATION"
    )


class EnrollmentCommand(EnrollmentContract):
    command_id: UUID
    expected_revision: int = Field(strict=True, ge=0)


class ChoiceCommand(EnrollmentCommand):
    choice: Choice
    policy_version: int | None = Field(default=None, strict=True, ge=1)
    notice_version: int | None = Field(default=None, strict=True, ge=1)
    notice_sha256: str | None = Field(default=None, pattern=r"^[0-9a-f]{64}$")


class AssistanceDecision(EnrollmentCommand):
    decision: Literal["APPROVED", "DECLINED"]
    reason: Literal["IN_PERSON_CHECK", "APPROVED_ALTERNATIVE", "CONTACT_SUPPORT"]


class ReferenceMetadata(EnrollmentContract):
    id: UUID
    version: int
    policy_version: int
    model_revision: UUID
    expires_at: datetime
    state: Literal["ACTIVE", "REVOKED", "EXPIRED", "DELETED"]


class EnrollmentView(EnrollmentContract):
    student_id: UUID
    revision: int
    policy: EnrollmentPolicy | None
    choice: Choice | None
    choice_expires_at: datetime | None
    withdrawn_at: datetime | None
    assistance_state: AssistanceState
    assistance_reason: str | None
    eligibility: EnrollmentEligibility
    references: list[ReferenceMetadata]
    capture_available: Literal[False] = False


class AssistanceItem(EnrollmentContract):
    student_id: UUID
    revision: int
    state: AssistanceState
    requested_at: datetime


class AssistancePage(EnrollmentContract):
    items: list[AssistanceItem]
    offset: int
    limit: int
