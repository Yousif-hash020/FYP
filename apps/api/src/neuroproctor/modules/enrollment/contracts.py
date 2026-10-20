"""Metadata-only enrollment contracts and fail-closed trusted-context eligibility."""

from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field


class EnrollmentContract(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class EnrollmentNotice(EnrollmentContract):
    schema_version: Literal["1"]
    institution_id: UUID
    policy_version: int = Field(strict=True, ge=1)
    notice_version: int = Field(strict=True, ge=1)
    notice_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    purpose: Literal["identity_reference"] = "identity_reference"
    assisted_alternative: Literal[True] = True


class EnrollmentChoiceRequest(EnrollmentContract):
    """Public metadata: identity, approval and model scores are server-owned."""

    schema_version: Literal["1"]
    policy_version: int = Field(strict=True, ge=1)
    notice_version: int = Field(strict=True, ge=1)
    choice: Literal["BIOMETRIC", "ASSISTED", "DECLINED"]


class EnrollmentWithdrawalRequest(EnrollmentContract):
    schema_version: Literal["1"]
    reference_id: UUID
    reference_version: int = Field(strict=True, ge=1)


class EnrollmentAuthority(EnrollmentContract):
    """Trusted current owning-port snapshot; never accept this as a public request.

    Future adapters must re-read current ownership, policy, approval and choice before
    capture or template access. This initial core supplies no persistence or authorization API.
    """

    institution_id: UUID
    actor_user_id: UUID
    student_user_id: UUID
    student_institution_id: UUID
    authenticated: bool = Field(strict=True)
    active_student: bool = Field(strict=True)
    notice: EnrollmentNotice
    processing_basis_approval_sha256: str | None = Field(default=None, pattern=r"^[0-9a-f]{64}$")
    processing_basis_approved_until: AwareDatetime | None = None
    choice: Literal["BIOMETRIC", "ASSISTED", "DECLINED"] | None = None
    choice_policy_version: int | None = Field(default=None, strict=True, ge=1)
    choice_notice_version: int | None = Field(default=None, strict=True, ge=1)
    choice_expires_at: AwareDatetime | None = None
    withdrawn_at: AwareDatetime | None = None
    accepted_quality_model_revision: UUID | None = None
    quality_runtime_available: bool = Field(default=False, strict=True)


EligibilityReason = Literal[
    "OWNER_ACCESS_DENIED",
    "PROCESSING_BASIS_NOT_APPROVED",
    "CHOICE_WITHDRAWN",
    "ASSISTED_OR_DECLINED",
    "CURRENT_CHOICE_REQUIRED",
    "MODEL_NOT_CONFIGURED",
    "MODEL_RUNTIME_UNAVAILABLE",
    "QUALITY_CHECK_REQUIRED",
]


class EnrollmentEligibility(EnrollmentContract):
    biometric_capture_eligible: bool
    assisted_alternative_available: bool
    quality: Literal["NOT_ANALYZED"] = "NOT_ANALYZED"
    reason: EligibilityReason


def enrollment_eligibility(
    authority: EnrollmentAuthority, *, now: datetime
) -> EnrollmentEligibility:
    """Evaluate a trusted current snapshot without capturing or assessing a person."""
    if now.tzinfo is None or now.utcoffset() is None:
        raise ValueError("Eligibility requires an aware server timestamp")
    if (
        not authority.authenticated
        or not authority.active_student
        or authority.actor_user_id != authority.student_user_id
        or authority.institution_id != authority.student_institution_id
        or authority.institution_id != authority.notice.institution_id
    ):
        return EnrollmentEligibility(
            biometric_capture_eligible=False,
            assisted_alternative_available=False,
            reason="OWNER_ACCESS_DENIED",
        )

    def blocked(reason: EligibilityReason) -> EnrollmentEligibility:
        return EnrollmentEligibility(
            biometric_capture_eligible=False,
            assisted_alternative_available=True,
            reason=reason,
        )

    if authority.withdrawn_at is not None:
        return blocked("CHOICE_WITHDRAWN")
    if authority.choice in {"ASSISTED", "DECLINED"}:
        return blocked("ASSISTED_OR_DECLINED")
    if (
        authority.processing_basis_approval_sha256 is None
        or authority.processing_basis_approved_until is None
        or now >= authority.processing_basis_approved_until
    ):
        return blocked("PROCESSING_BASIS_NOT_APPROVED")
    if (
        authority.choice != "BIOMETRIC"
        or authority.choice_policy_version != authority.notice.policy_version
        or authority.choice_notice_version != authority.notice.notice_version
        or authority.choice_expires_at is None
        or now >= authority.choice_expires_at
    ):
        return blocked("CURRENT_CHOICE_REQUIRED")
    if authority.accepted_quality_model_revision is None:
        return blocked("MODEL_NOT_CONFIGURED")
    if not authority.quality_runtime_available:
        return blocked("MODEL_RUNTIME_UNAVAILABLE")
    return EnrollmentEligibility(
        biometric_capture_eligible=True,
        assisted_alternative_available=True,
        reason="QUALITY_CHECK_REQUIRED",
    )
