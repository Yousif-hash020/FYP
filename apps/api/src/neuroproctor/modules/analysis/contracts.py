"""Versioned metadata-only analysis contracts; no caller-selected code or media URLs."""

from datetime import datetime
from typing import Annotated, Literal, Self
from uuid import UUID

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, model_validator

Digest = Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")]
Task = Literal["person_objects", "face_verification", "presentation_attack", "pose", "audio"]
Source = Literal["camera", "microphone", "screen_share"]


class Contract(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class Timebase(Contract):
    numerator: int = Field(strict=True, ge=1, le=1_000_000_000)
    denominator: int = Field(strict=True, ge=1, le=1_000_000_000)


class FrameReference(Contract):
    segment_id: UUID
    pts: int = Field(strict=True, ge=0, le=9_007_199_254_740_991)
    timebase: Timebase
    sha256: Digest

    @model_validator(mode="after")
    def bounded_timestamp(self) -> Self:
        if self.pts * self.timebase.numerator > 86_400 * self.timebase.denominator:
            raise ValueError("PTS exceeds the supported 24-hour segment window")
        return self


class AnalysisRequest(Contract):
    schema_version: Literal["1"]
    request_id: UUID
    institution_id: UUID
    attempt_id: UUID
    recording_id: UUID
    policy_version: int = Field(strict=True, ge=1)
    task: Task
    source: Source
    model_revision: UUID | None = None
    captured_at: AwareDatetime
    deadline: AwareDatetime
    frames: tuple[FrameReference, ...] = Field(min_length=1, max_length=32)

    @model_validator(mode="after")
    def coherent_frames(self) -> Self:
        if (self.task == "audio") != (self.source == "microphone"):
            raise ValueError("Task and media source do not match")
        first = self.frames[0]
        if any(
            frame.segment_id != first.segment_id or frame.timebase != first.timebase
            for frame in self.frames
        ):
            raise ValueError("One request must use one segment and timebase")
        if any(a.pts >= b.pts for a, b in zip(self.frames, self.frames[1:], strict=False)):
            raise ValueError("Frame PTS must increase strictly")
        if self.captured_at > self.deadline:
            raise ValueError("Capture must precede the processing deadline")
        return self


class NotAnalyzed(Contract):
    schema_version: Literal["1"] = "1"
    request_id: UUID
    institution_id: UUID
    attempt_id: UUID
    recording_id: UUID
    task: Task
    source: Source
    model_revision: UUID | None
    status: Literal["NOT_ANALYZED"] = "NOT_ANALYZED"
    reason: Literal["MODEL_NOT_CONFIGURED", "MODEL_RUNTIME_UNAVAILABLE"]
    captured_at: datetime
    frames: tuple[FrameReference, ...]


class ModelManifest(Contract):
    """A manifest describes a quarantined artifact; it does not confer approval."""

    schema_version: Literal["1"]
    revision: UUID
    task: Task
    format: Literal["onnx", "safetensors"]
    artifact_sha256: Digest
    artifact_bytes: int = Field(strict=True, ge=1, le=268_435_456)
    config_sha256: Digest
    dataset_manifest_sha256: Digest
    license_expression: str = Field(min_length=1, max_length=128, pattern=r"^[A-Za-z0-9 .()+-]+$")
    provenance_sha256: Digest
    labels: tuple[str, ...] = Field(min_length=1, max_length=256)

    @model_validator(mode="after")
    def valid_labels(self) -> Self:
        if len(set(self.labels)) != len(self.labels) or any(
            not label.strip() or len(label) > 80 or any(ord(c) < 32 for c in label)
            for label in self.labels
        ):
            raise ValueError("Labels must be unique, bounded and printable")
        return self
