from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator

from neuroproctor.modules.attempts.media_access import MediaPurpose

MediaSource = Literal["camera", "microphone", "screen_share"]


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class MediaGrantRequest(StrictModel):
    command_id: UUID
    purpose: MediaPurpose
    device_id: UUID | None = None
    lease_generation: int | None = Field(default=None, strict=True, ge=1)

    @model_validator(mode="after")
    def device_scope(self) -> "MediaGrantRequest":
        if self.purpose == "student":
            if self.device_id is None or self.lease_generation is None:
                raise ValueError("Student grant requires a current device lease")
        elif self.device_id is not None or self.lease_generation is not None:
            raise ValueError("Viewer cannot supply a student device lease")
        return self


class MediaGrant(StrictModel):
    id: UUID
    attempt_id: UUID
    purpose: MediaPurpose
    expires_at: datetime
    status: Literal["ISSUED", "REVOKED", "EXPIRED"]
    signaling_path: str
    can_publish: bool
    can_subscribe: bool
    allowed_sources: list[MediaSource]
    coverage: Literal["NOT_ANALYZED"] = "NOT_ANALYZED"
    recording: Literal["NOT_IMPLEMENTED"] = "NOT_IMPLEMENTED"


class ServiceCapability(StrictModel):
    """Future restricted service contract. Public grant requests cannot select it."""

    purpose: Literal["recorder", "ai_sampler"]
    can_publish: Literal[False] = False
    can_subscribe: Literal[True] = True
    can_publish_data: Literal[False] = False
    can_administer: Literal[False] = False
