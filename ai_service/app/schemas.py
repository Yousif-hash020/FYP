"""Pydantic schemas and contracts for NeuroProctor AI Inference Service."""

from __future__ import annotations

from typing import Any, Literal
from uuid import UUID
from pydantic import BaseModel, Field


class ModelStatus(BaseModel):
    name: str
    loaded: bool
    device: str
    artifact_path: str
    latency_ms: float = 0.0


class ReadinessResponse(BaseModel):
    status: Literal["READY", "INITIALIZING", "ERROR"]
    service: str = "neuroproctor-ai-service"
    device: str
    models: dict[str, ModelStatus]
    vram_allocated_mb: float = 0.0
    vram_total_mb: float = 4096.0
    enrolled_templates: int = 0
    message: str = ""


class FrameInferenceRequest(BaseModel):
    group_session_id: UUID
    camera_source: Literal["laptop_webcam", "mobile_camera"]
    frame_base64: str = Field(min_length=20)
    timestamp_ms: float | None = None
    student_id: UUID | None = None
    exam_id: UUID | None = None
    institution_id: UUID | None = None


class CandidateTelemetrySchema(BaseModel):
    track_id: int
    candidate_id: str | None = None
    face_bbox: list[float]
    desk_roi: list[float] | None = None
    head_pitch: float = 0.0
    head_yaw: float = 0.0
    head_roll: float = 0.0
    gaze_direction: str = "FORWARD"
    identity_status: str = "PENDING_VERIFICATION"
    identity_confidence: float = 0.0
    identity_reason: str = ""
    attendance_status: str = "PENDING_REVIEW"
    suspicion_score: float = 0.0
    associated_phone: bool = False
    requires_review: bool = False
    behavior_state: str = "NORMAL_EXAMINATION_FOCUS"
    is_writing: bool = False
    has_answer_sheet: bool = False
    last_analyzed_frame: int = 0


class DetectedObjectSchema(BaseModel):
    bbox: list[float]
    confidence: float
    track_id: int | None = None
    label: str


class FrameInferenceResponse(BaseModel):
    status: str = "SUCCESS"
    group_session_id: str
    camera_source: str
    frame_width: int
    frame_height: int
    candidate_count: int
    candidates: list[CandidateTelemetrySchema]
    detected_persons: list[DetectedObjectSchema]
    detected_phones: list[DetectedObjectSchema]
    generated_alerts: list[dict[str, Any]]
    alert_generated: bool
    requires_human_review: bool
    is_writing: bool
    fps: float
    latency_ms: float
    inference_device: str
    vram_used_mb: float
