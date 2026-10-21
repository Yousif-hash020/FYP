"""Private metadata contracts. No capture, vectors, similarity scores or match claims."""

from datetime import UTC, datetime
from typing import Annotated, Literal, Self
from uuid import UUID

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, field_validator, model_validator

Digest = Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")]
TriggerKind = Literal["PRE_EXAM", "CADENCE", "RECONNECT", "STAFF_REQUEST"]
AttemptState = Literal[
    "CREATED", "CHECK_IN", "READY", "ACTIVE", "DISCONNECTED", "INTERRUPTED", "SUBMITTED", "ENDED"
]


class Contract(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    @field_validator(
        "approved_until",
        "valid_until",
        "created_at",
        "expires_at",
        "scheduled_at",
        "deadline",
        "completed_at",
        "observed_at",
        mode="before",
        check_fields=False,
    )
    @classmethod
    def explicit_time(cls, value: object) -> object:
        if value is not None and not isinstance(value, (str, datetime)):
            raise ValueError("An explicit aware timestamp is required")
        return value

    @field_validator("*", mode="after")
    @classmethod
    def utc(cls, value: object) -> object:
        if isinstance(value, datetime):
            if value.tzinfo is None or value.utcoffset() is None:
                raise ValueError("An aware server timestamp is required")
            return value.astimezone(UTC)
        return value


class VerificationPolicy(Contract):
    """Server-owned proposed policy; no existing exam flag grants these permissions."""

    enabled: bool = Field(default=False, strict=True)
    version: int = Field(strict=True, ge=1)
    notice_version: int = Field(strict=True, ge=1)
    notice_sha256: Digest
    processing_basis_approval_sha256: Digest | None = None
    approved_until: AwareDatetime | None = None
    cadence_seconds: int = Field(default=300, strict=True, ge=30, le=3600)
    cooldown_seconds: int = Field(default=15, strict=True, ge=1, le=300)
    max_attempts: int = Field(default=3, strict=True, ge=1, le=3)
    request_ttl_seconds: int = Field(default=30, strict=True, ge=5, le=60)


class ScopeBinding(Contract):
    institution_id: UUID
    attempt_id: UUID
    exam_id: UUID
    student_id: UUID
    exam_policy_version: int = Field(strict=True, ge=1)
    policy_version: int = Field(strict=True, ge=1)
    notice_version: int = Field(strict=True, ge=1)
    notice_sha256: Digest
    lease_generation: int = Field(strict=True, ge=1)
    enrollment_revision: int = Field(strict=True, ge=0)
    verification_choice_revision: int = Field(default=0, strict=True, ge=0)
    enrollment_policy_version: int | None = Field(default=None, strict=True, ge=1)
    reference_id: UUID | None = None
    reference_version: int | None = Field(default=None, strict=True, ge=1)
    model_revision: UUID | None = None

    @model_validator(mode="after")
    def reference_anchor(self) -> Self:
        anchors = (
            self.enrollment_policy_version,
            self.reference_id,
            self.reference_version,
            self.model_revision,
        )
        if any(value is not None for value in anchors) and (
            any(value is None for value in anchors) or self.enrollment_revision == 0
        ):
            raise ValueError("A reference requires its complete current enrollment binding")
        return self


class VerificationScope(Contract):
    """Private owning-port snapshot; never an API request or durable authorization grant."""

    binding: ScopeBinding
    actor_id: UUID
    state: AttemptState
    acknowledgement_current: bool = Field(strict=True)
    valid_until: AwareDatetime
    connection_generation: int = Field(default=0, strict=True, ge=0)


class CurrentAuthority(Contract):
    scope: VerificationScope
    policy: VerificationPolicy


class VerificationTrigger(Contract):
    id: UUID
    kind: TriggerKind
    created_at: AwareDatetime
    expires_at: AwareDatetime
    staff_request_id: UUID | None = None
    reconnect_generation: int | None = Field(default=None, strict=True, ge=1)

    @model_validator(mode="after")
    def trigger_anchor(self) -> Self:
        if self.expires_at <= self.created_at:
            raise ValueError("A trigger needs a current bounded interval")
        if (self.expires_at - self.created_at).total_seconds() > 3600:
            raise ValueError("A trigger is limited to one hour")
        if (self.kind == "STAFF_REQUEST") != (self.staff_request_id is not None):
            raise ValueError("Only staff triggers require an owning request id")
        if (self.kind == "RECONNECT") != (self.reconnect_generation is not None):
            raise ValueError("Only reconnect triggers require a connection generation")
        return self


class VerificationRequest(Contract):
    request_id: UUID
    binding: ScopeBinding
    trigger: VerificationTrigger
    attempt_index: int = Field(strict=True, ge=1, le=3)
    scheduled_at: AwareDatetime
    deadline: AwareDatetime

    @model_validator(mode="after")
    def interval(self) -> Self:
        if (
            not self.trigger.created_at
            <= self.scheduled_at
            < self.deadline
            <= self.trigger.expires_at
        ):
            raise ValueError("A request must remain inside its trigger interval")
        if (self.deadline - self.scheduled_at).total_seconds() > 60:
            raise ValueError("A private request is limited to sixty seconds")
        return self


class ReferenceDescriptor(Contract):
    """Metadata only; resolving this descriptor never decrypts or returns a template."""

    institution_id: UUID
    student_id: UUID
    id: UUID
    version: int = Field(strict=True, ge=1)
    model_revision: UUID
    enrollment_policy_version: int = Field(strict=True, ge=1)
    enrollment_revision: int = Field(strict=True, ge=1)
    expires_at: AwareDatetime


class RuntimeAvailability(Contract):
    model_revision: UUID | None = None
    runtime_available: bool = Field(default=False, strict=True)

    @model_validator(mode="after")
    def model_required(self) -> Self:
        if self.runtime_available and self.model_revision is None:
            raise ValueError("A runtime needs an exact model revision")
        return self


class MetadataProcessingReceipt(Contract):
    """This slice cannot represent an actual model evaluation or successful verification."""

    request_id: UUID
    binding: ScopeBinding
    reference_id: UUID
    reference_version: int = Field(strict=True, ge=1)
    model_revision: UUID
    status: Literal["NOT_ANALYZED"] = "NOT_ANALYZED"
    reason: Literal["VERIFICATION_NOT_IMPLEMENTED"] = "VERIFICATION_NOT_IMPLEMENTED"


ResultReason = Literal[
    "SCOPE_DENIED",
    "REQUEST_EXPIRED",
    "PROCESSING_NOT_AUTHORIZED",
    "MODEL_NOT_CONFIGURED",
    "MODEL_RUNTIME_UNAVAILABLE",
    "REFERENCE_UNAVAILABLE",
    "AUTHORIZATION_CHANGED",
    "VERIFICATION_NOT_IMPLEMENTED",
    "PRIVATE_PORT_UNAVAILABLE",
    "CLOCK_INVALID",
]


class VerificationResult(Contract):
    request_id: UUID
    status: Literal["NOT_ANALYZED"] = "NOT_ANALYZED"
    reason: ResultReason
    capture_available: Literal[False] = False
    assisted_alternative_available: Literal[True] = True
    automatic_action: Literal["NONE"] = "NONE"
