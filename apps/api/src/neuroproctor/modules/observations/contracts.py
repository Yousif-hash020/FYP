"""Typed contracts for visual proctoring observations: person, objects, tracking, and pose."""

from datetime import UTC, datetime
from typing import Annotated, Literal, Self
from uuid import UUID

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, field_validator, model_validator

Digest = Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")]
ObjectLabel = Literal["phone", "book", "calculator", "screen", "notes", "device"]
GazeDirection = Literal[
    "FORWARD", "LOOKING_LEFT", "LOOKING_RIGHT", "LOOKING_UP", "LOOKING_DOWN", "AWAY", "UNKNOWN"
]
PhoneOwnershipStatus = Literal["NONE", "UNASSOCIATED", "NEAR_HAND", "UNKNOWN_OWNERSHIP"]
ObservationStatus = Literal["OBSERVED", "UNCERTAIN", "NOT_ANALYZED"]
Capability = Literal["person", "phone", "head_pose", "eye"]
SessionStatus = Literal["ACTIVE", "COMPLETED"]
Source = Literal["camera", "screen_share"]


class Contract(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    @field_validator("*", mode="after")
    @classmethod
    def utc(cls, value: object) -> object:
        if isinstance(value, datetime):
            if value.tzinfo is None or value.utcoffset() is None:
                raise ValueError("An explicit aware server timestamp is required")
            return value.astimezone(UTC)
        return value


class BoundingBox(Contract):
    """Normalized spatial coordinates bounded within [0.0, 1.0]."""

    ymin: float = Field(ge=0.0, le=1.0)
    xmin: float = Field(ge=0.0, le=1.0)
    ymax: float = Field(ge=0.0, le=1.0)
    xmax: float = Field(ge=0.0, le=1.0)

    @model_validator(mode="after")
    def valid_extents(self) -> Self:
        if self.ymin >= self.ymax:
            raise ValueError("ymin must be strictly less than ymax")
        if self.xmin >= self.xmax:
            raise ValueError("xmin must be strictly less than xmax")
        return self


class PersonObservation(Contract):
    """Detected candidate person with persistent tracking ID."""

    track_id: int = Field(ge=0, le=1_000_000)
    bbox: BoundingBox
    confidence: float = Field(ge=0.0, le=1.0)
    is_primary: bool = True


class PhoneAssociation(Contract):
    """Association of detected mobile device to candidate.

    Report uncertainty/unknown ownership and never imply phone ownership without evidence.
    """

    status: PhoneOwnershipStatus = "UNKNOWN_OWNERSHIP"
    associated_track_id: int | None = Field(default=None, ge=0, le=1_000_000)
    distance_metric: float | None = Field(default=None, ge=0.0, le=2.0)

    @model_validator(mode="after")
    def validate_association(self) -> Self:
        if self.status == "NONE" and self.associated_track_id is not None:
            raise ValueError("No track ID may be associated when status is NONE")
        return self


class ObjectObservation(Contract):
    """Detected object with bounded confidence and candidate association."""

    label: ObjectLabel
    bbox: BoundingBox
    confidence: float = Field(ge=0.0, le=1.0)
    track_id: int | None = Field(default=None, ge=0, le=1_000_000)
    association: PhoneAssociation = Field(default_factory=PhoneAssociation)


class HeadPoseObservation(Contract):
    """Estimated head orientation angles and coarse gaze direction."""

    yaw: float = Field(ge=-180.0, le=180.0)
    pitch: float = Field(ge=-90.0, le=90.0)
    roll: float = Field(ge=-180.0, le=180.0)
    gaze: GazeDirection = "FORWARD"
    confidence: float = Field(ge=0.0, le=1.0)


class FrameObservation(Contract):
    """Per-frame proctoring observation with precise timestamp and tracking metadata."""

    pts: int = Field(ge=0, le=9_007_199_254_740_991)
    timebase_num: int = Field(ge=1, le=1_000_000_000)
    timebase_den: int = Field(ge=1, le=1_000_000_000)
    frame_sha256: Digest
    segment_id: UUID
    person_count: int = Field(ge=0, le=32)
    persons: tuple[PersonObservation, ...] = Field(default=(), max_length=16)
    objects: tuple[ObjectObservation, ...] = Field(default=(), max_length=32)
    pose: HeadPoseObservation | None = None
    uncertainty: float = Field(ge=0.0, le=1.0)
    status: ObservationStatus = "OBSERVED"
    model_revision: UUID | None = None
    # Empty preserves existing clients. New runtimes explicitly distinguish an
    # unavailable detector from an observed negative for each capability.
    capabilities: dict[Capability, ObservationStatus] = Field(default_factory=dict, max_length=4)
    capability_models: dict[Capability, Digest] = Field(default_factory=dict, max_length=4)

    @model_validator(mode="after")
    def validate_coherence(self) -> Self:
        if self.status != "NOT_ANALYZED" and len(self.persons) != self.person_count:
            raise ValueError("Person count must match length of detected persons")
        if self.status == "NOT_ANALYZED" and self.uncertainty != 1.0:
            raise ValueError("Unanalyzed frames must report uncertainty=1.0")
        return self


class CreateSessionRequest(Contract):
    """Request to initialize an observation ingestion stream."""

    recording_id: UUID
    source: Source = "camera"


class BatchIngestRequest(Contract):
    """Batched submission of consecutive frame observations."""

    session_id: UUID
    frames: tuple[FrameObservation, ...] = Field(min_length=1, max_length=64)

    @model_validator(mode="after")
    def validate_frame_order(self) -> Self:
        pts_list = [f.pts for f in self.frames]
        for a, b in zip(pts_list, pts_list[1:], strict=False):
            if a >= b:
                raise ValueError("Frames within a batch must have strictly increasing PTS")
        first_segment = self.frames[0].segment_id
        for frame in self.frames:
            if frame.segment_id != first_segment:
                raise ValueError("All frames in a single batch must belong to the same segment")
        return self


class ObservationSessionView(Contract):
    """Summary of an active or finalized observation stream session."""

    id: UUID
    institution_id: UUID
    attempt_id: UUID
    exam_id: UUID
    recording_id: UUID
    source: Source
    status: SessionStatus
    last_pts: int = Field(ge=0)
    frame_count: int = Field(ge=0)
    created_at: AwareDatetime
    completed_at: AwareDatetime | None = None


class ObservationQuery(Contract):
    """Filter parameters for querying frame observations."""

    start_pts: int | None = Field(default=None, ge=0)
    end_pts: int | None = Field(default=None, ge=0)
    limit: int = Field(default=100, ge=1, le=500)
    latest: bool = False
    source: Source | None = None
    worker_only: bool = False
    min_uncertainty: float | None = Field(default=None, ge=0.0, le=1.0)

    @model_validator(mode="after")
    def validate_range(self) -> Self:
        if (
            self.start_pts is not None
            and self.end_pts is not None
            and self.start_pts > self.end_pts
        ):
            raise ValueError("start_pts must not exceed end_pts")
        return self


class ObservationSummaryView(Contract):
    """Aggregated observation metrics for downstream temporal and incident analysis."""

    session_id: UUID
    attempt_id: UUID
    total_frames: int = Field(ge=0)
    multiple_person_frames: int = Field(ge=0)
    phone_detected_frames: int = Field(ge=0)
    looking_away_frames: int = Field(ge=0)
    uncertain_frames: int = Field(ge=0)
    duration_seconds: float = Field(ge=0.0)
