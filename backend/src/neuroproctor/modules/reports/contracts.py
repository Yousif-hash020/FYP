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
    time_window_start: datetime | None = None
    time_window_end: datetime | None = None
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
    associated_sessions: list[dict[str, Any]] = Field(default_factory=list)
    distinction_notice: str = Field(
        default=(
            "AI observations reflect unadjudicated statistical anomalies and "
            "must never be interpreted as confirmed misconduct without human review."
        ),
        max_length=512,
    )
    generated_at: datetime


class DashboardStatsResponse(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    total_sessions: int = Field(ge=0)
    total_alerts: int = Field(default=0, ge=0)
    scheduled_sessions: int = Field(ge=0)
    live_sessions: int = Field(ge=0)
    completed_sessions: int = Field(ge=0)
    canceled_sessions: int = Field(ge=0)
    pending_acceptance_sessions: int = Field(ge=0)
    total_candidates: int = Field(ge=0)
    generated_at: datetime


class CandidateReportItem(BaseModel):
    model_config = ConfigDict(extra="ignore")

    student_id: UUID
    student_name: str
    student_number: str
    attendance_status: str
    identity_verification_status: str = "PENDING_UNVERIFIED"
    individual_monitoring_status: str
    review_status: str = "PENDING"
    compliance_score: float
    has_compliance_score: bool = True
    total_events: int
    critical_events: int
    pending_events: int = 0
    confirmed_events: int = 0
    dismissed_events: int = 0
    verification_method: str | None = None
    first_verified_at: datetime | None = None


class IncidentReportItem(BaseModel):
    model_config = ConfigDict(extra="ignore")

    id: UUID
    event_code: str
    category: str
    severity: str
    confidence: float
    wall_clock_time: datetime | None = None
    timestamp_offset_seconds: int
    timecode: str
    first_seen_timecode: str | None = None
    last_seen_timecode: str | None = None
    occurrence_count: int = 1
    description: str
    evidence_frame_url: str | None = None
    evidence_reference: str | None = None
    student_name: str | None = None
    student_number: str | None = None
    review_status: str = "PENDING_REVIEW"
    reviewer_decision: str | None = None
    resolution_notes: str | None = None
    source: str = "AI"
    camera_source: str = "Candidate Proximity Camera 1"


class LifecycleHistoryItem(BaseModel):
    model_config = ConfigDict(extra="ignore")

    event_type: str
    timestamp: datetime | None = None
    actor: str
    reason: str
    description: str


class SessionSmartReportResponse(BaseModel):
    model_config = ConfigDict(extra="ignore")

    session_id: UUID
    session_code: str
    title: str
    exam_id: UUID | None = None
    exam_title: str
    course_id: UUID | None = None
    course_code: str
    institution_name: str = "Demo University"
    room_location: str | None = None
    timezone: str = "UTC"
    status: str
    assignment_status: str
    primary_invigilator_id: UUID | None = None
    primary_invigilator_name: str
    assigned_at: datetime | None = None
    responded_at: datetime | None = None
    decline_reason: str | None = None
    created_at: datetime | None = None
    updated_at: datetime | None = None
    scheduled_start: datetime | None = None
    scheduled_end: datetime | None = None
    actual_start: datetime | None = None
    actual_end: datetime | None = None
    duration_minutes: int
    elapsed_duration_minutes: int | None = None
    cancellation_reason: str | None = None
    canceled_at: datetime | None = None
    canceled_by: str | UUID | None = None
    canceled_before_monitoring: bool = False
    registered_candidates_count: int = 0
    unique_observed_candidates_count: int = 0
    identity_verification: dict[str, int] = Field(default_factory=dict)
    ai_monitoring: dict[str, Any] = Field(default_factory=dict)
    candidates: list[CandidateReportItem] = Field(default_factory=list)
    incidents: list[IncidentReportItem] = Field(default_factory=list)
    lifecycle_history: list[LifecycleHistoryItem] = Field(default_factory=list)
    evidence_conclusion: str | None = None
    telemetry_reconciliation_notes: str | None = None
    status_message: str
    report_classification: str
    generated_at: datetime
    distinction_notice: str = (
        "AI observations reflect automated behavioral heuristics and candidate flags; "
        "they require human invigilator review and do NOT constitute established findings of academic misconduct."
    )
    legal_disclaimer: str = (
        "NeuroProctor AI reports are decision-support documents, not disciplinary verdicts. "
        "Academic misconduct determinations are reserved exclusively for authorized institutional authorities."
    )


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
