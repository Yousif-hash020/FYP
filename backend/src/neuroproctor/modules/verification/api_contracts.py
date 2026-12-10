"""Participant notice/choice and scheduling metadata; never public model input."""

from datetime import datetime
from typing import Literal, Self
from uuid import UUID

from pydantic import Field, model_validator

from neuroproctor.modules.verification.contracts import Contract

Choice = Literal["BIOMETRIC", "ASSISTED", "DECLINED"]
Action = Literal["CHOOSE_BIOMETRIC", "CHOOSE_ASSISTED", "DECLINE", "WITHDRAW", "CHECK"]


class VerificationCommand(Contract):
    command_id: UUID
    expected_revision: int = Field(strict=True, ge=0)
    action: Action
    policy_version: int | None = Field(default=None, strict=True, ge=1)
    notice_sha256: str | None = Field(default=None, pattern=r"^[0-9a-f]{64}$")
    device_id: UUID | None = None
    lease_generation: int | None = Field(default=None, strict=True, ge=1)

    @model_validator(mode="after")
    def command_fields(self) -> Self:
        if self.action == "CHECK":
            if self.device_id is None or self.lease_generation is None:
                raise ValueError("A check requires the current device lease")
        elif self.device_id is not None or self.lease_generation is not None:
            raise ValueError("Device fields are only accepted for checks")
        if self.action == "CHOOSE_BIOMETRIC":
            if self.policy_version is None or self.notice_sha256 is None:
                raise ValueError("Review the exact verification notice before choosing biometrics")
        elif self.policy_version is not None or self.notice_sha256 is not None:
            raise ValueError("Notice acknowledgement fields are only accepted for biometric choice")
        return self


class VerificationDisclosure(Contract):
    version: int
    notice_text: str
    notice_sha256: str
    enabled: bool
    approved_until: datetime | None
    processing_basis_recorded: bool
    purpose: Literal["continuous_face_verification"] = "continuous_face_verification"
    approval_status: Literal["DECLARED_BY_INSTITUTION_NOT_LEGAL_VERIFICATION"] = (
        "DECLARED_BY_INSTITUTION_NOT_LEGAL_VERIFICATION"
    )


class CheckMetadata(Contract):
    id: UUID
    kind: str
    reason: str
    created_at: datetime
    status: Literal["NOT_ANALYZED"] = "NOT_ANALYZED"


class VerificationView(Contract):
    attempt_id: UUID
    revision: int
    choice: Choice | None
    choice_policy_version: int | None
    withdrawn_at: datetime | None
    policy: VerificationDisclosure | None
    reason: str
    dispatch_count: int
    recent_checks: list[CheckMetadata]
    status: Literal["NOT_ANALYZED"] = "NOT_ANALYZED"
    capture_available: Literal[False] = False
    assisted_alternative_available: Literal[True] = True
    automatic_action: Literal["NONE"] = "NONE"
