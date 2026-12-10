"""Own-attempt PAD choice metadata; never public diagnostic or media input."""

from datetime import UTC, datetime
from typing import Literal, Self
from uuid import UUID

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, field_validator, model_validator

Choice = Literal["ALLOW_PAD", "ASSISTED", "DECLINED"]
Action = Literal["ALLOW_PAD", "CHOOSE_ASSISTED", "DECLINE", "WITHDRAW", "CHECK"]


class PublicContract(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    @field_validator(
        "approved_until", "created_at", "withdrawn_at", mode="before", check_fields=False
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


class PadCommand(PublicContract):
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
        if self.action == "ALLOW_PAD":
            if self.policy_version is None or self.notice_sha256 is None:
                raise ValueError("Review the exact PAD notice before allowing PAD metadata")
        elif self.policy_version is not None or self.notice_sha256 is not None:
            raise ValueError("Notice acknowledgement fields are only accepted for PAD choice")
        return self


class PadDisclosure(PublicContract):
    version: int = Field(strict=True, ge=1)
    notice_text: str = Field(min_length=20, max_length=4000)
    notice_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    enabled: bool = Field(strict=True)
    approved_until: AwareDatetime | None
    processing_basis_recorded: bool = Field(strict=True)
    purpose: Literal["presentation_attack_metadata"] = "presentation_attack_metadata"
    approval_status: Literal["DECLARED_BY_INSTITUTION_NOT_LEGAL_VERIFICATION"] = (
        "DECLARED_BY_INSTITUTION_NOT_LEGAL_VERIFICATION"
    )


class PadCheckMetadata(PublicContract):
    id: UUID
    reason: str
    created_at: AwareDatetime
    status: Literal["NOT_ANALYZED"] = "NOT_ANALYZED"


class PadView(PublicContract):
    attempt_id: UUID
    revision: int = Field(strict=True, ge=0)
    choice: Choice | None
    choice_policy_version: int | None = Field(strict=True, ge=1)
    withdrawn_at: AwareDatetime | None
    policy: PadDisclosure | None
    reason: str
    dispatch_count: int = Field(strict=True, ge=0, le=64)
    recent_checks: list[PadCheckMetadata] = Field(max_length=5)
    status: Literal["NOT_ANALYZED"] = "NOT_ANALYZED"
    source_authenticity: Literal["NOT_ATTESTED"] = "NOT_ATTESTED"
    liveness: Literal["NOT_ASSESSED"] = "NOT_ASSESSED"
    capture_available: Literal[False] = False
    assisted_alternative_available: Literal[True] = True
    automatic_action: Literal["NONE"] = "NONE"
