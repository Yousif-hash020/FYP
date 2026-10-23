"""Strict private metadata only: no images, inference scores or authenticity claims."""

from datetime import UTC, datetime
from typing import Annotated, Literal, Self
from uuid import UUID

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, field_validator, model_validator

Digest = Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")]
Purpose = Literal["presentation_attack_metadata"]
MAX_OBSERVATIONS = 32
MAX_REQUEST_SECONDS = 10


class Contract(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    @field_validator("*", mode="after")
    @classmethod
    def utc(cls, value: object) -> object:
        if isinstance(value, datetime):
            if value.tzinfo is None or value.utcoffset() is None:
                raise ValueError("An explicit aware server timestamp is required")
            return value.astimezone(UTC)
        return value


class PadPolicy(Contract):
    enabled: bool = False
    purpose: Purpose = "presentation_attack_metadata"
    version: int = Field(ge=1)
    notice_version: int = Field(ge=1)
    notice_sha256: Digest
    processing_basis_approval_sha256: Digest | None = None
    approved_until: AwareDatetime | None = None
    max_observations: int = Field(default=MAX_OBSERVATIONS, ge=1, le=MAX_OBSERVATIONS)
    timestamp_gap_ms: int = Field(default=1000, ge=100, le=10_000)


class ScopeBinding(Contract):
    source: Literal["camera"] = "camera"
    institution_id: UUID
    student_id: UUID
    attempt_id: UUID
    exam_id: UUID
    exam_policy_version: int = Field(ge=1)
    device_id: UUID
    lease_generation: int = Field(ge=1)
    pad_policy_version: int = Field(ge=1)
    pad_notice_version: int = Field(ge=1)
    pad_notice_sha256: Digest
    pad_choice_revision: int = Field(ge=1)


class PadRequest(Contract):
    request_id: UUID
    binding: ScopeBinding
    scheduled_at: AwareDatetime
    deadline: AwareDatetime

    @model_validator(mode="after")
    def interval(self) -> Self:
        if not 0 < (self.deadline - self.scheduled_at).total_seconds() <= MAX_REQUEST_SECONDS:
            raise ValueError("Private PAD metadata requests are limited to ten seconds")
        return self


class CurrentAuthority(Contract):
    """A current owning-port snapshot, never an API payload or reusable authorization grant."""

    binding: ScopeBinding
    actor_id: UUID
    state: Literal[
        "CREATED",
        "CHECK_IN",
        "READY",
        "ACTIVE",
        "DISCONNECTED",
        "INTERRUPTED",
        "SUBMITTED",
        "ENDED",
    ]
    session_current: bool
    membership_current: bool
    student_current: bool
    lease_current: bool
    acknowledgement_current: bool
    valid_until: AwareDatetime
    policy: PadPolicy
    choice_purpose: Purpose
    choice: Literal["ALLOW_PAD", "ASSISTED", "DECLINED", "WITHDRAWN"]
    choice_revision: int = Field(ge=1)
    choice_recorded_at: AwareDatetime
    choice_valid_until: AwareDatetime


class ModelAvailability(Contract):
    """Accepted registry anchors with snapshot validity distinct from actual model expiry.

    approved_until stays None when the registry has no genuine approval expiry.
    valid_until bounds this private snapshot; it is never a new approval grant.
    """

    task: Literal["presentation_attack"] = "presentation_attack"
    model_revision: UUID | None = None
    accepted: bool = False
    runtime_available: bool = False
    approval_sha256: Digest | None = None
    approved_until: AwareDatetime | None = None
    valid_until: AwareDatetime | None = None

    @model_validator(mode="after")
    def accepted_anchor(self) -> Self:
        if self.accepted and (
            self.model_revision is None or self.approval_sha256 is None or self.valid_until is None
        ):
            raise ValueError(
                "Acceptance requires exact registry anchors and bounded snapshot validity"
            )
        if self.runtime_available and not self.accepted:
            raise ValueError("Runtime availability cannot substitute for accepted PAD approval")
        return self


class TrackObservation(Contract):
    """Trusted metadata, never client-selected diagnostics or a statement of source identity."""

    sequence: int = Field(ge=0, le=65_535)
    observed_at: AwareDatetime
    kind: Literal[
        "TIMESTAMP_SAMPLE",
        "TRACK_STARTED",
        "TRACK_ENDED",
        "SOURCE_CHANGED",
        "TIMESTAMP_DISCONTINUITY",
    ]
    track_generation: int = Field(ge=1, le=256)
    source_generation: int = Field(ge=1, le=256)


class TrustedProvenance(Contract):
    binding: ScopeBinding
    revision: int = Field(ge=1)
    window_start: AwareDatetime
    window_end: AwareDatetime
    valid_until: AwareDatetime
    observations: tuple[TrackObservation, ...] = Field(min_length=1, max_length=MAX_OBSERVATIONS)

    @model_validator(mode="after")
    def bounded_window(self) -> Self:
        if not 0 <= (self.window_end - self.window_start).total_seconds() <= MAX_REQUEST_SECONDS:
            raise ValueError("Trusted metadata windows are limited to ten seconds")
        if (
            self.valid_until <= self.window_end
            or (self.valid_until - self.window_start).total_seconds() > MAX_REQUEST_SECONDS
        ):
            raise ValueError("Trusted metadata must have bounded current validity")
        previous = -1
        for observation in self.observations:
            if observation.sequence <= previous:
                raise ValueError("Trusted observation sequence must be strictly increasing")
            if not self.window_start <= observation.observed_at <= self.window_end:
                raise ValueError("Trusted observations must remain inside their window")
            previous = observation.sequence
        return self


TechnicalCode = Literal[
    "TRACK_CONTINUITY_UNCERTAIN",
    "SOURCE_CONTINUITY_UNCERTAIN",
    "TIMESTAMP_GAP",
    "TIMESTAMP_ORDER_UNCERTAIN",
]


class TechnicalObservation(Contract):
    code: TechnicalCode
    count: int = Field(ge=1, le=MAX_OBSERVATIONS)
    uncertainty: Literal["TECHNICAL_CONTEXT_ONLY"] = "TECHNICAL_CONTEXT_ONLY"


ResultReason = Literal[
    "SCOPE_DENIED",
    "PROCESSING_NOT_AUTHORIZED",
    "MODEL_NOT_CONFIGURED",
    "MODEL_RUNTIME_UNAVAILABLE",
    "PROVENANCE_UNAVAILABLE",
    "AUTHORIZATION_CHANGED",
    "REQUEST_EXPIRED",
    "CLOCK_INVALID",
    "PRIVATE_PORT_UNAVAILABLE",
    "METADATA_ONLY",
]


class PadResult(Contract):
    request_id: UUID
    reason: ResultReason
    status: Literal["NOT_ANALYZED"] = "NOT_ANALYZED"
    source_authenticity: Literal["NOT_ATTESTED"] = "NOT_ATTESTED"
    liveness: Literal["NOT_ASSESSED"] = "NOT_ASSESSED"
    automatic_action: Literal["NONE"] = "NONE"
    assisted_alternative_available: Literal[True] = True
    capture_available: Literal[False] = False
    observations: tuple[TechnicalObservation, ...] = Field(default=(), max_length=4)
    caveat: Literal["TECHNICAL_METADATA_CANNOT_ESTABLISH_LIVENESS_OR_ATTACK"] = (
        "TECHNICAL_METADATA_CANNOT_ESTABLISH_LIVENESS_OR_ATTACK"
    )

    @field_validator("capture_available", "assisted_alternative_available", mode="before")
    @classmethod
    def explicit_boolean(cls, value: object) -> object:
        if type(value) is not bool:
            raise ValueError("An explicit boolean is required")
        return value

    @model_validator(mode="after")
    def no_partial_private_result(self) -> Self:
        if self.reason != "METADATA_ONLY" and self.observations:
            raise ValueError("Denied or unavailable work must not disclose private observations")
        return self
