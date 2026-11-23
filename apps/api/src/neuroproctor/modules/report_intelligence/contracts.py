"""Data contracts for the 15-Point Invigilator Report Intelligence Engine."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal
from uuid import UUID, uuid4
from pydantic import BaseModel, Field


class StudentInfoSection(BaseModel):
    student_id: UUID
    student_number: str
    full_name: str
    email: str
    department: str
    program: str
    institution: str


class ExamInfoSection(BaseModel):
    exam_id: UUID
    course_code: str
    exam_title: str
    scheduled_start: datetime
    scheduled_end: datetime
    duration_minutes: int
    invigilator_name: str


class BiometricVerificationSection(BaseModel):
    status: Literal["VERIFIED", "UNVERIFIED", "MISMATCH", "INCONCLUSIVE"]
    model: str = "ArcFace ResNet-50 (512-d)"
    mean_cosine_similarity: float
    verification_checks_count: int
    baseline_enrolled_at: str


class FacePresenceSection(BaseModel):
    tracking_rate_percent: float
    face_absent_incidents_count: int
    total_absent_duration_seconds: float
    max_single_absence_seconds: float


class MultiplePersonsSection(BaseModel):
    detected: bool
    incident_count: int
    timestamps: list[str] = Field(default_factory=list)
    confidence_levels: list[float] = Field(default_factory=list)


class PhoneDetectionSection(BaseModel):
    detected: bool
    incident_count: int
    timestamps: list[str] = Field(default_factory=list)
    max_confidence: float
    bounding_box_available: bool


class HeadPoseSection(BaseModel):
    model: str = "6DRepNet Continuous SO(3)"
    deviations_count: int
    mean_yaw_degrees: float
    mean_pitch_degrees: float
    max_yaw_deviation_degrees: float


class GazeMonitoringSection(BaseModel):
    model: str = "L2CS-Net 3D ResNet-50"
    screen_focus_percent: float
    diversions_count: int
    sustained_diversions_count: int


class AntiSpoofingSection(BaseModel):
    model: str = "Dual-Branch MobileNetV3 + MiniFASNet V2"
    status: Literal["PASSED", "ATTACK_FLAGGED", "SUSPICIOUS"]
    mean_liveness_score: float
    attack_incidents_count: int


class TimelineEntry(BaseModel):
    timecode: str
    event_code: str
    category: str
    severity: str
    confidence: float
    description: str


class EvidenceReference(BaseModel):
    event_code: str
    type: Literal["video_clip", "frame_snapshot", "biometric_trace"]
    url: str
    timecode: str


class FullInvigilatorReport(BaseModel):
    """Authoritative 15-Point Invigilator Examination Report."""

    report_id: UUID = Field(default_factory=uuid4)
    report_code: str
    session_id: UUID
    session_code: str
    generated_at: datetime
    is_demo: bool = True
    scope: Literal["session_level", "student_specific"] = "session_level"
    registered_candidates_count: int = 0
    verified_attendance_count: int = 0
    attendance_summary: str = "Not recorded"
    monitoring_coverage_percent: float | None = None
    alert_severity_distribution: dict[str, int] = Field(default_factory=dict)
    alert_category_distribution: dict[str, int] = Field(default_factory=dict)
    evidence_limitations: str = (
        "Preliminary automated AI observations require human adjudication before drawing academic integrity conclusions."
    )

    # 1. Student Information
    student_info: StudentInfoSection

    # 2. Examination Information
    exam_info: ExamInfoSection

    # 3. Identity Verification
    identity_verification: BiometricVerificationSection

    # 4. Face Presence
    face_presence: FacePresenceSection

    # 5. Multiple Person Detection
    multiple_person_detection: MultiplePersonsSection

    # 6. Phone Detection
    phone_detection: PhoneDetectionSection

    # 7. Head Pose Analysis
    head_pose_analysis: HeadPoseSection

    # 8. Gaze Monitoring
    gaze_monitoring: GazeMonitoringSection

    # 9. Anti-Spoofing Results
    anti_spoofing_results: AntiSpoofingSection

    # 10. Chronological Event Timeline
    chronological_timeline: list[TimelineEntry]

    # 11. Evidence References
    evidence_references: list[EvidenceReference]

    # 12. AI-Generated Summary
    ai_generated_summary: str
    overall_compliance_score: float | None = None
    compliance_assessment: str = "Compliance Assessment: Pending Human Review"

    # 13. Invigilator Notes
    invigilator_notes: str | None = None

    # 14. Human Review Status
    human_review_status: Literal["PENDING", "APPROVED", "FLAGGED", "DISMISSED", "ESCALATED"] = "PENDING"

    # 15. Final Human Decision
    final_human_decision: str | None = None
    reviewed_by: str | None = None
    reviewed_at: datetime | None = None

    distinction_notice: str = (
        "AI observations reflect unadjudicated candidate flags and must never be interpreted "
        "as confirmed misconduct without human review."
    )
    legal_disclaimer: str = (
        "NeuroProctor AI reports are decision-support documents, not disciplinary verdicts. "
        "Academic misconduct determinations are reserved exclusively for authorized institutional authorities."
    )


class ExaminationSessionSummaryReport(BaseModel):
    """Report 1: Complete examination session summary."""

    report_id: UUID = Field(default_factory=uuid4)
    report_code: str
    session_id: UUID
    session_code: str
    exam_title: str
    course_code: str
    student_name: str
    student_number: str
    invigilator_name: str
    scheduled_start: datetime
    scheduled_end: datetime
    duration_minutes: int
    total_events: int
    critical_events: int
    overall_compliance_score: float | None = None
    compliance_assessment: str = "Compliance Assessment: Pending Human Review"
    registered_candidates_count: int = 0
    verified_candidates_count: int = 0
    attendance_summary: str = "Not recorded"
    human_review_status: str
    executive_summary: str
    evidence_count: int
    generated_at: datetime
    distinction_notice: str = (
        "AI observations reflect unadjudicated candidate flags and must never be interpreted as confirmed misconduct without human review."
    )
    legal_disclaimer: str = (
        "NeuroProctor AI reports are decision-support documents, not disciplinary verdicts."
    )


class StudentActivitySummaryReport(BaseModel):
    """Report 2: Student-wise activity summary."""

    report_id: UUID = Field(default_factory=uuid4)
    student_id: UUID
    student_number: str
    full_name: str
    email: str
    department: str
    program: str
    session_code: str
    exam_title: str
    scope: str = "student_specific"
    overall_compliance_score: float | None = None
    compliance_assessment: str = "Compliance Assessment: Pending Human Review"
    biometric_identity_status: str
    tracking_rate_percent: float
    screen_focus_percent: float
    head_pose_stability: str
    anomalous_events_count: int
    activity_timeline: list[TimelineEntry] = Field(default_factory=list)
    behavioral_observation: str
    generated_at: datetime
    distinction_notice: str = (
        "AI observations reflect unadjudicated candidate flags and must never be interpreted as confirmed misconduct without human review."
    )
    legal_disclaimer: str = (
        "NeuroProctor AI reports are decision-support documents, not disciplinary verdicts."
    )


class SuspiciousIncidentDetail(BaseModel):
    incident_id: str
    event_code: str
    category: str
    severity: str
    confidence: float
    timecode: str
    wall_clock_time: datetime
    description: str
    evidence_frame_url: str | None = None
    bounding_box: list[float] | None = None
    alert_status: str


class SuspiciousIncidentSummaryReport(BaseModel):
    """Report 3: Suspicious incident summary."""

    report_id: UUID = Field(default_factory=uuid4)
    session_id: UUID
    session_code: str
    exam_title: str
    student_name: str
    student_number: str
    total_incidents: int
    critical_incidents: int
    incidents: list[SuspiciousIncidentDetail] = Field(default_factory=list)
    forensic_synthesis: str
    human_review_status: str
    generated_at: datetime
    distinction_notice: str = (
        "Signals listed represent automated sensor observations and require human invigilator verification before drawing academic conclusions."
    )
    legal_disclaimer: str = (
        "NeuroProctor AI reports are decision-support documents, not disciplinary verdicts."
    )


class AlertTimelineStatusReport(BaseModel):
    """Report 4: Alert timeline and status summary."""

    report_id: UUID = Field(default_factory=uuid4)
    session_id: UUID
    session_code: str
    exam_title: str
    student_name: str
    total_alerts: int
    unresolved_alerts_count: int
    acknowledged_alerts_count: int
    dismissed_alerts_count: int
    alerts: list[dict[str, Any]] = Field(default_factory=list)
    timeline_summary: str
    generated_at: datetime
    distinction_notice: str = (
        "AI observations reflect unadjudicated candidate flags and must never be interpreted as confirmed misconduct without human review."
    )
    legal_disclaimer: str = (
        "NeuroProctor AI reports are decision-support documents, not disciplinary verdicts."
    )


class InstitutionAdminSummaryReport(BaseModel):
    """Report 6: Institution-level administrative summary."""

    report_id: UUID = Field(default_factory=uuid4)
    institution_id: UUID
    institution_name: str
    generated_at: datetime
    total_students: int
    total_invigilators: int
    total_courses: int
    total_exams: int
    total_sessions: int
    total_events: int
    total_alerts: int
    average_compliance_rating: float
    sessions_requiring_review: int
    review_backlog_percent: float
    system_health_status: str
    administrative_recommendations: str
    distinction_notice: str = (
        "Aggregated statistics represent automated operational metrics and preliminary system telemetry."
    )


class SessionComparisonResult(BaseModel):
    session_codes: list[str]
    student_names: list[str]
    compliance_scores: list[float]
    critical_event_counts: list[int]
    phone_incident_counts: list[int]
    multiple_person_counts: list[int]
    similarity_score: float
    comparative_summary: str
