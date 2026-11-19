from datetime import datetime
from enum import StrEnum
from typing import Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator


class ReportScopeType(StrEnum):
    EXAM = "EXAM"
    ATTEMPT = "ATTEMPT"
    INSTITUTION_ANALYTICS = "INSTITUTION_ANALYTICS"


class ExportFormat(StrEnum):
    JSON = "JSON"
    CSV = "CSV"


class ExportJobStatus(StrEnum):
    PENDING = "PENDING"
    COMPLETED = "COMPLETED"
    EXPIRED = "EXPIRED"
    FAILED = "FAILED"


class ContinuityEventSummary(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    stream_id: str = Field(min_length=1, max_length=128)
    event_type: str = Field(min_length=1, max_length=64)
    timestamp: datetime
    duration_seconds: float | None = Field(default=None, ge=0.0)
    details: dict[str, Any] = Field(default_factory=dict)


class AISignalSummary(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    signal_type: str = Field(min_length=1, max_length=64)
    timestamp: datetime
    confidence: float = Field(ge=0.0, le=1.0)
    uncertainty: float = Field(ge=0.0, le=1.0)
    model_version: str = Field(min_length=1, max_length=64)
    label: str = Field(default="AI_CANDIDATE_OBSERVATION", max_length=64)
    details: dict[str, Any] = Field(default_factory=dict)


class HumanReviewSummary(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    reviewer_id: UUID
    decision: str = Field(min_length=1, max_length=32)
    rationale: str = Field(min_length=1, max_length=8192)
    decided_at: datetime
    legal_hold: bool = False


class CounterevidenceSummary(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    statement: str = Field(min_length=1, max_length=8192)
    submitted_at: datetime
    has_attachment: bool = False
    file_name: str | None = Field(default=None, max_length=256)
    file_size_bytes: int | None = Field(default=None, ge=0)


class AppealSummary(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    appeal_id: UUID
    grounds: str = Field(min_length=1, max_length=8192)
    status: str = Field(min_length=1, max_length=32)
    supervisory_rationale: str | None = Field(default=None, max_length=8192)
    decided_at: datetime | None = None


class AttemptActivityTimelineReport(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    attempt_id: UUID
    exam_id: UUID
    student_id: UUID
    student_name: str = Field(min_length=1, max_length=256)
    status: str = Field(min_length=1, max_length=32)
    started_at: datetime | None = None
    ended_at: datetime | None = None
    duration_seconds: float | None = Field(default=None, ge=0.0)
    continuity_events: list[ContinuityEventSummary] = Field(default_factory=list)
    ai_signals: list[AISignalSummary] = Field(default_factory=list)
    human_reviews: list[HumanReviewSummary] = Field(default_factory=list)
    counterevidence: list[CounterevidenceSummary] = Field(default_factory=list)
    appeals: list[AppealSummary] = Field(default_factory=list)
    verdict_summary: str = Field(min_length=1, max_length=64)
    distinction_notice: str = Field(
        default=(
            "AI observations reflect unadjudicated candidate flags and must "
            "never be interpreted as confirmed misconduct without human review."
        ),
        max_length=512,
    )
    generated_at: datetime


class ExamSummaryReport(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    exam_id: UUID
    exam_title: str = Field(min_length=1, max_length=256)
    time_window_start: datetime
    time_window_end: datetime
    total_enrolled: int = Field(ge=0)
    total_attempts: int = Field(ge=0)
    active_attempts: int = Field(ge=0)
    completed_attempts: int = Field(ge=0)
    ai_flags_count: int = Field(ge=0)
    verified_anomalies_count: int = Field(ge=0)
    dismissed_flags_count: int = Field(ge=0)
    pending_review_count: int = Field(ge=0)
    appeals_count: int = Field(ge=0)
    upheld_appeals_count: int = Field(ge=0)
    overturned_appeals_count: int = Field(ge=0)
    distinction_notice: str = Field(
        default=(
            "AI observations reflect unadjudicated statistical anomalies and "
            "must never be interpreted as confirmed misconduct without human review."
        ),
        max_length=512,
    )
    generated_at: datetime


class OperationalAnalyticsReport(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    institution_id: UUID
    time_window_start: datetime
    time_window_end: datetime
    total_ai_flags_generated: int = Field(ge=0)
    total_human_reviews_completed: int = Field(ge=0)
    false_alarm_rate: float = Field(ge=0.0, le=1.0)
    anomaly_confirmation_rate: float = Field(ge=0.0, le=1.0)
    mean_review_latency_seconds: float | None = Field(default=None, ge=0.0)
    total_appeals: int = Field(ge=0)
    appeal_overturn_rate: float = Field(ge=0.0, le=1.0)
    distinction_notice: str = Field(
        default=(
            "Operational metrics calculate human review adjudication rates "
            "against statistical AI flags to monitor algorithmic calibration and fairness."
        ),
        max_length=512,
    )
    generated_at: datetime


class CreateExportRequest(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    report_type: ReportScopeType
    format: ExportFormat
    exam_id: UUID | None = None
    attempt_id: UUID | None = None

    @model_validator(mode="after")
    def validate_scope_bindings(self) -> "CreateExportRequest":
        if self.report_type == ReportScopeType.EXAM and self.exam_id is None:
            raise ValueError("exam_id is required when report_type is EXAM")
        if self.report_type == ReportScopeType.ATTEMPT and self.attempt_id is None:
            raise ValueError("attempt_id is required when report_type is ATTEMPT")
        return self


class ReportExportManifest(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    export_id: UUID
    institution_id: UUID
    requested_by_id: UUID
    report_type: ReportScopeType
    format: ExportFormat
    status: ExportJobStatus
    manifest_sha256: str = Field(min_length=64, max_length=64)
    file_size_bytes: int = Field(ge=0)
    download_url: str | None = Field(default=None, max_length=512)
    expires_at: datetime
    created_at: datetime


class ReportDownloadReceipt(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    export_id: UUID
    downloaded_at: datetime
    download_count: int = Field(ge=1)
    manifest_sha256: str = Field(min_length=64, max_length=64)
