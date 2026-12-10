"""Data models and schemas for NeuroProctor Demo University."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any, Literal, overload
from uuid import UUID, uuid4
from pydantic import BaseModel, Field


@overload
def _to_utc(dt: datetime) -> datetime: ...


@overload
def _to_utc(dt: None) -> None: ...


def _to_utc(dt: datetime | None) -> datetime | None:
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=UTC)
    return dt.astimezone(UTC)


DEMO_DEFAULT_INSTITUTION_ID = UUID("00000000-0000-0000-0000-000000000001")


class DemoInstitution(BaseModel):
    id: UUID = Field(default=DEMO_DEFAULT_INSTITUTION_ID)
    code: str
    display_name: str
    is_demo: bool = True
    created_at: datetime


class DemoStudent(BaseModel):
    id: UUID = Field(default_factory=uuid4)
    institution_id: UUID = Field(default=DEMO_DEFAULT_INSTITUTION_ID)
    student_number: str
    full_name: str
    email: str
    department: str
    program: str
    year_of_study: int
    is_demo: bool = True
    enrolled_at: datetime
    biometric_enrolled: bool = True
    face_enrolled: bool = False
    compliance_rating: float = 0.98


class DemoInvigilator(BaseModel):
    id: UUID = Field(default_factory=uuid4)
    institution_id: UUID = Field(default=DEMO_DEFAULT_INSTITUTION_ID)
    staff_number: str
    full_name: str
    email: str
    department: str
    assigned_exams_count: int = 0
    is_demo: bool = True


class DemoAdministrator(BaseModel):
    id: UUID = Field(default_factory=uuid4)
    institution_id: UUID = Field(default=DEMO_DEFAULT_INSTITUTION_ID)
    staff_number: str
    full_name: str
    email: str
    role: Literal["university_admin", "exam_admin"]
    is_demo: bool = True


class DemoCourse(BaseModel):
    id: UUID = Field(default_factory=uuid4)
    institution_id: UUID = Field(default=DEMO_DEFAULT_INSTITUTION_ID)
    code: str
    name: str
    department: str
    credits: int
    term: str
    is_demo: bool = True


class DemoExam(BaseModel):
    id: UUID = Field(default_factory=uuid4)
    institution_id: UUID = Field(default=DEMO_DEFAULT_INSTITUTION_ID)
    course_id: UUID
    course_code: str
    title: str
    duration_minutes: int
    scheduled_start: datetime
    scheduled_end: datetime
    invigilator_id: UUID
    invigilator_name: str
    ruleset: dict[str, Any]
    status: Literal["SCHEDULED", "IN_PROGRESS", "COMPLETED", "GRADING"]
    is_demo: bool = True


class DemoAIEvent(BaseModel):
    id: UUID = Field(default_factory=uuid4)
    institution_id: UUID = Field(default=DEMO_DEFAULT_INSTITUTION_ID)
    event_code: str
    session_id: UUID
    timestamp_offset_seconds: float
    wall_clock_time: datetime
    category: Literal[
        "face_presence",
        "face_verification",
        "multiple_persons",
        "phone_detected",
        "head_pose_deviation",
        "gaze_deviation",
        "presentation_attack",
        "camera_dropout",
        "system_alert",
    ]
    severity: Literal["INFO", "LOW", "MEDIUM", "HIGH", "CRITICAL"]
    confidence: float
    bounding_box: list[float] | None = None  # [ymin, xmin, ymax, xmax] normalized
    description: str
    evidence_frame_url: str | None = None
    is_demo: bool = True


class DemoSession(BaseModel):
    id: UUID = Field(default_factory=uuid4)
    institution_id: UUID = Field(default=DEMO_DEFAULT_INSTITUTION_ID)
    session_code: str
    exam_id: UUID
    exam_title: str
    course_code: str
    student_id: UUID
    student_name: str
    student_number: str
    invigilator_id: UUID
    invigilator_name: str
    scenario_type: str
    status: Literal["COMPLETED", "FLAGGED_FOR_REVIEW", "IN_PROGRESS", "TERMINATED", "DISMISSED"]
    start_time: datetime
    end_time: datetime
    duration_seconds: float
    total_events: int = 0
    critical_events: int = 0
    compliance_score: float = 1.0
    video_url: str
    video_duration_seconds: float
    human_review_status: Literal["PENDING", "APPROVED", "FLAGGED", "DISMISSED", "ESCALATED"]
    human_decision_notes: str | None = None
    is_demo: bool = True


class DemoKnowledgeDoc(BaseModel):
    id: UUID = Field(default_factory=uuid4)
    institution_id: UUID = Field(default=DEMO_DEFAULT_INSTITUTION_ID)
    doc_id: str
    title: str
    category: Literal[
        "technical_documentation",
        "examination_policy",
        "student_guide",
        "invigilator_protocol",
        "troubleshooting",
        "ai_model_card",
        "governance_privacy",
    ]
    scope: Literal["public", "student", "invigilator", "admin"]
    content: str
    last_updated: datetime
    version: str
    is_demo: bool = True


class DemoReport(BaseModel):
    id: UUID = Field(default_factory=uuid4)
    institution_id: UUID = Field(default=DEMO_DEFAULT_INSTITUTION_ID)
    report_code: str
    session_id: UUID
    student_id: UUID
    student_name: str
    exam_id: UUID
    exam_title: str
    generated_at: datetime
    sections: dict[str, Any]
    ai_summary: str
    compliance_score: float
    human_status: str
    is_demo: bool = True


class DemoGroupSession(BaseModel):
    id: UUID = Field(default_factory=uuid4)
    institution_id: UUID = Field(default=DEMO_DEFAULT_INSTITUTION_ID)
    session_code: str
    title: str
    exam_id: UUID
    exam_title: str
    course_id: UUID
    course_code: str
    primary_invigilator_id: UUID
    primary_invigilator_name: str
    scheduled_start: datetime
    scheduled_end: datetime
    actual_start: datetime | None = None
    actual_end: datetime | None = None
    duration_minutes: int
    status: Literal["SCHEDULED", "IN_PROGRESS", "COMPLETED", "CANCELLED"] = "SCHEDULED"
    assignment_status: Literal["PENDING", "ACCEPTED", "DECLINED", "REVOKED"] = "PENDING"
    decline_reason: str | None = None
    assigned_at: datetime | None = None
    responded_at: datetime | None = None
    room_location: str | None = None
    is_demo: bool = True
    created_at: datetime = Field(default_factory=datetime.utcnow)

    @property
    def actual_duration_minutes(self) -> float | None:
        """Calculates actual examination duration in minutes from real start and end timestamps."""
        if self.actual_start and self.actual_end:
            delta = self.actual_end - self.actual_start
            return round(delta.total_seconds() / 60.0, 2)
        return None

    @property
    def actual_duration_seconds(self) -> float | None:
        """Calculates actual examination duration in seconds from real start and end timestamps."""
        if self.actual_start and self.actual_end:
            delta = self.actual_end - self.actual_start
            return round(delta.total_seconds(), 2)
        return None


class DemoGroupSessionAssignmentHistory(BaseModel):
    id: UUID = Field(default_factory=uuid4)
    institution_id: UUID = Field(default=DEMO_DEFAULT_INSTITUTION_ID)
    group_session_id: UUID
    invigilator_id: UUID
    invigilator_name: str
    assigned_by: UUID | None = None
    assigned_at: datetime
    status: Literal["PENDING", "ACCEPTED", "DECLINED", "REVOKED"]
    responded_at: datetime | None = None
    decline_reason: str | None = None
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))


class DemoSessionParticipant(BaseModel):
    id: UUID = Field(default_factory=uuid4)
    institution_id: UUID = Field(default=DEMO_DEFAULT_INSTITUTION_ID)
    group_session_id: UUID
    student_id: UUID
    student_name: str
    student_number: str
    join_time: datetime | None = None
    leave_time: datetime | None = None
    attendance_status: Literal["SCHEDULED", "PRESENT", "ABSENT", "LATE", "DISMISSED"] = "SCHEDULED"
    individual_monitoring_status: Literal["ACTIVE", "FLAGGED", "CLEARED", "TERMINATED"] = "ACTIVE"
    individual_report_id: UUID | None = None
    individual_report_code: str | None = None
    compliance_score: float = 1.0
    total_events: int = 0
    critical_events: int = 0
    high_events: int = 0
    medium_events: int = 0
    low_events: int = 0
    is_demo: bool = True


class DemoStudentSessionEvent(BaseModel):
    id: UUID = Field(default_factory=uuid4)
    institution_id: UUID = Field(default=DEMO_DEFAULT_INSTITUTION_ID)
    group_session_id: UUID
    participant_id: UUID
    student_id: UUID
    event_code: str
    timestamp_offset_seconds: float
    wall_clock_time: datetime
    category: str
    severity: Literal["INFO", "LOW", "MEDIUM", "HIGH", "CRITICAL"]
    confidence: float
    description: str
    bounding_box: list[float] | None = None
    evidence_frame_url: str | None = None
    is_demo: bool = True


# ==============================================================================
# Persistent SQLAlchemy ORM Models
# ==============================================================================

from sqlalchemy import (
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    JSON,
    String,
    Text,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column
from neuroproctor.common.database import Base


class DemoInstitutionRow(Base):
    """Institutional tenant record for Demo University."""

    __tablename__ = "demo_institutions"

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True)
    code: Mapped[str] = mapped_column(String(32), unique=True, nullable=False)
    display_name: Mapped[str] = mapped_column(String(120), nullable=False)
    is_demo: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    def to_pydantic(self) -> DemoInstitution:
        return DemoInstitution(
            id=self.id,
            code=self.code,
            display_name=self.display_name,
            is_demo=self.is_demo,
            created_at=self.created_at,
        )


class DemoStudentRow(Base):
    """Persistent student record in Demo University."""

    __tablename__ = "demo_students"

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True)
    institution_id: Mapped[UUID] = mapped_column(
        Uuid, ForeignKey("demo_institutions.id"), index=True, nullable=False
    )
    student_number: Mapped[str] = mapped_column(String(32), nullable=False)
    full_name: Mapped[str] = mapped_column(String(120), nullable=False)
    email: Mapped[str] = mapped_column(String(255), nullable=False)
    department: Mapped[str] = mapped_column(String(120), nullable=False)
    program: Mapped[str] = mapped_column(String(120), nullable=False)
    year_of_study: Mapped[int] = mapped_column(Integer, nullable=False)
    biometric_enrolled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    face_encoding: Mapped[list[float] | None] = mapped_column(JSON, nullable=True)
    compliance_rating: Mapped[float] = mapped_column(Float, default=0.98, nullable=False)
    enrolled_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    is_demo: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    __table_args__ = (
        UniqueConstraint("institution_id", "student_number", name="uq_demo_student_number"),
    )

    def to_pydantic(self) -> DemoStudent:
        return DemoStudent(
            id=self.id,
            institution_id=self.institution_id,
            student_number=self.student_number,
            full_name=self.full_name,
            email=self.email,
            department=self.department,
            program=self.program,
            year_of_study=self.year_of_study,
            is_demo=self.is_demo,
            enrolled_at=self.enrolled_at,
            biometric_enrolled=self.biometric_enrolled,
            face_enrolled=bool(self.face_encoding is not None and len(self.face_encoding) == 512),
            compliance_rating=self.compliance_rating,
        )


class DemoInvigilatorRow(Base):
    """Persistent invigilator/proctor record in Demo University."""

    __tablename__ = "demo_invigilators"

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True)
    institution_id: Mapped[UUID] = mapped_column(
        Uuid, ForeignKey("demo_institutions.id"), index=True, nullable=False
    )
    staff_number: Mapped[str] = mapped_column(String(32), nullable=False)
    full_name: Mapped[str] = mapped_column(String(120), nullable=False)
    email: Mapped[str] = mapped_column(String(255), nullable=False)
    department: Mapped[str] = mapped_column(String(120), nullable=False)
    assigned_exams_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    is_demo: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    __table_args__ = (
        UniqueConstraint("institution_id", "staff_number", name="uq_demo_invig_staff_number"),
    )

    def to_pydantic(self) -> DemoInvigilator:
        return DemoInvigilator(
            id=self.id,
            institution_id=self.institution_id,
            staff_number=self.staff_number,
            full_name=self.full_name,
            email=self.email,
            department=self.department,
            assigned_exams_count=self.assigned_exams_count,
            is_demo=self.is_demo,
        )


class DemoAdministratorRow(Base):
    """Persistent university/exam administrator record."""

    __tablename__ = "demo_administrators"

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True)
    institution_id: Mapped[UUID] = mapped_column(
        Uuid, ForeignKey("demo_institutions.id"), index=True, nullable=False
    )
    staff_number: Mapped[str] = mapped_column(String(32), nullable=False)
    full_name: Mapped[str] = mapped_column(String(120), nullable=False)
    email: Mapped[str] = mapped_column(String(255), nullable=False)
    role: Mapped[str] = mapped_column(String(32), nullable=False)
    is_demo: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    __table_args__ = (
        UniqueConstraint("institution_id", "staff_number", name="uq_demo_admin_staff_number"),
    )

    def to_pydantic(self) -> DemoAdministrator:
        return DemoAdministrator(
            id=self.id,
            institution_id=self.institution_id,
            staff_number=self.staff_number,
            full_name=self.full_name,
            email=self.email,
            role=self.role,
            is_demo=self.is_demo,
        )


class DemoCourseRow(Base):
    """Persistent course curriculum record."""

    __tablename__ = "demo_courses"

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True)
    institution_id: Mapped[UUID] = mapped_column(
        Uuid, ForeignKey("demo_institutions.id"), index=True, nullable=False
    )
    code: Mapped[str] = mapped_column(String(32), nullable=False)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    department: Mapped[str] = mapped_column(String(120), nullable=False)
    credits: Mapped[int] = mapped_column(Integer, nullable=False)
    term: Mapped[str] = mapped_column(String(32), nullable=False)
    is_demo: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    __table_args__ = (
        UniqueConstraint("institution_id", "code", name="uq_demo_course_code"),
    )

    def to_pydantic(self) -> DemoCourse:
        return DemoCourse(
            id=self.id,
            institution_id=self.institution_id,
            code=self.code,
            name=self.name,
            department=self.department,
            credits=self.credits,
            term=self.term,
            is_demo=self.is_demo,
        )


class DemoExamRow(Base):
    """Persistent examination schedule and ruleset record."""

    __tablename__ = "demo_exams"

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True)
    institution_id: Mapped[UUID] = mapped_column(
        Uuid, ForeignKey("demo_institutions.id"), index=True, nullable=False
    )
    course_id: Mapped[UUID] = mapped_column(
        Uuid, ForeignKey("demo_courses.id"), nullable=False
    )
    course_code: Mapped[str] = mapped_column(String(32), nullable=False)
    title: Mapped[str] = mapped_column(String(120), nullable=False)
    duration_minutes: Mapped[int] = mapped_column(Integer, nullable=False)
    scheduled_start: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    scheduled_end: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    invigilator_id: Mapped[UUID] = mapped_column(
        Uuid, ForeignKey("demo_invigilators.id"), nullable=False
    )
    invigilator_name: Mapped[str] = mapped_column(String(120), nullable=False)
    ruleset: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False)
    timezone: Mapped[str | None] = mapped_column(String(64), nullable=True, default="UTC")
    is_demo: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    def to_pydantic(self) -> DemoExam:
        return DemoExam(
            id=self.id,
            institution_id=self.institution_id,
            course_id=self.course_id,
            course_code=self.course_code,
            title=self.title,
            duration_minutes=self.duration_minutes,
            scheduled_start=self.scheduled_start,
            scheduled_end=self.scheduled_end,
            invigilator_id=self.invigilator_id,
            invigilator_name=self.invigilator_name,
            ruleset=self.ruleset,
            status=self.status,
            is_demo=self.is_demo,
        )


class DemoSessionRow(Base):
    """Persistent individual examination attempt/session record."""

    __tablename__ = "demo_sessions"

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True)
    institution_id: Mapped[UUID] = mapped_column(
        Uuid, ForeignKey("demo_institutions.id"), index=True, nullable=False
    )
    session_code: Mapped[str] = mapped_column(String(32), nullable=False)
    exam_id: Mapped[UUID] = mapped_column(
        Uuid, ForeignKey("demo_exams.id"), nullable=False
    )
    exam_title: Mapped[str] = mapped_column(String(120), nullable=False)
    course_code: Mapped[str] = mapped_column(String(32), nullable=False)
    student_id: Mapped[UUID] = mapped_column(
        Uuid, ForeignKey("demo_students.id"), nullable=False
    )
    student_name: Mapped[str] = mapped_column(String(120), nullable=False)
    student_number: Mapped[str] = mapped_column(String(32), nullable=False)
    invigilator_id: Mapped[UUID] = mapped_column(
        Uuid, ForeignKey("demo_invigilators.id"), nullable=False
    )
    invigilator_name: Mapped[str] = mapped_column(String(120), nullable=False)
    scenario_type: Mapped[str] = mapped_column(String(64), nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False)
    start_time: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    end_time: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    duration_seconds: Mapped[float] = mapped_column(Float, nullable=False)
    total_events: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    critical_events: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    compliance_score: Mapped[float] = mapped_column(Float, default=1.0, nullable=False)
    video_url: Mapped[str] = mapped_column(String(500), nullable=False)
    video_duration_seconds: Mapped[float] = mapped_column(Float, nullable=False)
    human_review_status: Mapped[str] = mapped_column(String(32), nullable=False)
    human_decision_notes: Mapped[str | None] = mapped_column(String(1000), nullable=True)
    is_demo: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    __table_args__ = (
        UniqueConstraint("institution_id", "session_code", name="uq_demo_session_code"),
    )

    def to_pydantic(self) -> DemoSession:
        return DemoSession(
            id=self.id,
            institution_id=self.institution_id,
            session_code=self.session_code,
            exam_id=self.exam_id,
            exam_title=self.exam_title,
            course_code=self.course_code,
            student_id=self.student_id,
            student_name=self.student_name,
            student_number=self.student_number,
            invigilator_id=self.invigilator_id,
            invigilator_name=self.invigilator_name,
            scenario_type=self.scenario_type,
            status=self.status,
            start_time=self.start_time,
            end_time=self.end_time,
            duration_seconds=self.duration_seconds,
            total_events=self.total_events,
            critical_events=self.critical_events,
            compliance_score=self.compliance_score,
            video_url=self.video_url,
            video_duration_seconds=self.video_duration_seconds,
            human_review_status=self.human_review_status,
            human_decision_notes=self.human_decision_notes,
            is_demo=self.is_demo,
        )


class DemoAIEventRow(Base):
    """Persistent chronological AI event detection."""

    __tablename__ = "demo_ai_events"

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True)
    institution_id: Mapped[UUID] = mapped_column(
        Uuid, ForeignKey("demo_institutions.id"), index=True, nullable=False
    )
    event_code: Mapped[str] = mapped_column(String(64), nullable=False)
    session_id: Mapped[UUID] = mapped_column(
        Uuid, ForeignKey("demo_sessions.id", ondelete="CASCADE"), index=True, nullable=False
    )
    timestamp_offset_seconds: Mapped[float] = mapped_column(Float, nullable=False)
    wall_clock_time: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    category: Mapped[str] = mapped_column(String(64), nullable=False)
    severity: Mapped[str] = mapped_column(String(16), nullable=False)
    confidence: Mapped[float] = mapped_column(Float, nullable=False)
    bounding_box: Mapped[list[float] | None] = mapped_column(JSON, nullable=True)
    description: Mapped[str] = mapped_column(String(500), nullable=False)
    evidence_frame_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    is_demo: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    __table_args__ = (
        UniqueConstraint("institution_id", "event_code", name="uq_demo_event_code"),
    )

    def to_pydantic(self) -> DemoAIEvent:
        return DemoAIEvent(
            id=self.id,
            institution_id=self.institution_id,
            event_code=self.event_code,
            session_id=self.session_id,
            timestamp_offset_seconds=self.timestamp_offset_seconds,
            wall_clock_time=self.wall_clock_time,
            category=self.category,
            severity=self.severity,
            confidence=self.confidence,
            bounding_box=self.bounding_box,
            description=self.description,
            evidence_frame_url=self.evidence_frame_url,
            is_demo=self.is_demo,
        )


class DemoReportRow(Base):
    """Persistent 15-point examination integrity report."""

    __tablename__ = "demo_reports"

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True)
    institution_id: Mapped[UUID] = mapped_column(
        Uuid, ForeignKey("demo_institutions.id"), index=True, nullable=False
    )
    report_code: Mapped[str] = mapped_column(String(64), nullable=False)
    session_id: Mapped[UUID] = mapped_column(
        Uuid, ForeignKey("demo_sessions.id", ondelete="CASCADE"), index=True, nullable=False
    )
    student_id: Mapped[UUID] = mapped_column(
        Uuid, ForeignKey("demo_students.id"), nullable=False
    )
    student_name: Mapped[str] = mapped_column(String(120), nullable=False)
    exam_id: Mapped[UUID] = mapped_column(
        Uuid, ForeignKey("demo_exams.id"), nullable=False
    )
    exam_title: Mapped[str] = mapped_column(String(120), nullable=False)
    generated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    sections: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    ai_summary: Mapped[str] = mapped_column(Text, nullable=False)
    compliance_score: Mapped[float] = mapped_column(Float, nullable=False)
    human_status: Mapped[str] = mapped_column(String(32), nullable=False)
    is_demo: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    __table_args__ = (
        UniqueConstraint("institution_id", "report_code", name="uq_demo_report_code"),
    )

    def to_pydantic(self) -> DemoReport:
        return DemoReport(
            id=self.id,
            institution_id=self.institution_id,
            report_code=self.report_code,
            session_id=self.session_id,
            student_id=self.student_id,
            student_name=self.student_name,
            exam_id=self.exam_id,
            exam_title=self.exam_title,
            generated_at=self.generated_at,
            sections=self.sections,
            ai_summary=self.ai_summary,
            compliance_score=self.compliance_score,
            human_status=self.human_status,
            is_demo=self.is_demo,
        )


class RAGKnowledgeDocRow(Base):
    """Persistent institutional knowledge base policy document."""

    __tablename__ = "rag_knowledge_docs"

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True)
    institution_id: Mapped[UUID] = mapped_column(
        Uuid, ForeignKey("demo_institutions.id"), index=True, nullable=False
    )
    doc_id: Mapped[str] = mapped_column(String(64), nullable=False)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    category: Mapped[str] = mapped_column(String(64), nullable=False)
    scope: Mapped[str] = mapped_column(String(32), nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    version: Mapped[str] = mapped_column(String(32), nullable=False)
    last_updated: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    is_demo: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    __table_args__ = (
        UniqueConstraint("institution_id", "doc_id", name="uq_rag_doc_id"),
    )

    def to_pydantic(self) -> DemoKnowledgeDoc:
        return DemoKnowledgeDoc(
            id=self.id,
            institution_id=self.institution_id,
            doc_id=self.doc_id,
            title=self.title,
            category=self.category,
            scope=self.scope,
            content=self.content,
            last_updated=self.last_updated,
            version=self.version,
            is_demo=self.is_demo,
        )


class RAGKnowledgeChunkRow(Base):
    """Persistent chunk with 3072-dimensional Gemini embeddings."""

    __tablename__ = "rag_knowledge_chunks"

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True)
    institution_id: Mapped[UUID] = mapped_column(
        Uuid, ForeignKey("demo_institutions.id"), index=True, nullable=False
    )
    doc_id: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    chunk_index: Mapped[int] = mapped_column(Integer, nullable=False)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    category: Mapped[str] = mapped_column(String(64), nullable=False)
    scope: Mapped[str] = mapped_column(String(32), nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    embedding: Mapped[list[float] | None] = mapped_column(JSON, nullable=True)
    is_demo: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    __table_args__ = (
        UniqueConstraint("institution_id", "doc_id", "chunk_index", name="uq_rag_chunk_id"),
    )


class DemoGroupSessionRow(Base):
    """Persistent group-based university examination session."""

    __tablename__ = "group_sessions"

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True)
    institution_id: Mapped[UUID] = mapped_column(
        Uuid, ForeignKey("demo_institutions.id"), index=True, nullable=False
    )
    session_code: Mapped[str] = mapped_column(String(32), nullable=False)
    title: Mapped[str] = mapped_column(String(120), nullable=False)
    exam_id: Mapped[UUID] = mapped_column(
        Uuid, ForeignKey("demo_exams.id"), index=True, nullable=False
    )
    exam_title: Mapped[str] = mapped_column(String(120), nullable=False)
    course_id: Mapped[UUID] = mapped_column(
        Uuid, ForeignKey("demo_courses.id"), nullable=False
    )
    course_code: Mapped[str] = mapped_column(String(32), nullable=False)
    primary_invigilator_id: Mapped[UUID] = mapped_column(
        Uuid, ForeignKey("demo_invigilators.id"), nullable=False
    )
    primary_invigilator_name: Mapped[str] = mapped_column(String(120), nullable=False)
    scheduled_start: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    scheduled_end: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    actual_start: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    actual_end: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    duration_minutes: Mapped[int] = mapped_column(Integer, nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="SCHEDULED", nullable=False)
    assignment_status: Mapped[str] = mapped_column(String(32), default="PENDING", nullable=False)
    decline_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    assigned_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    responded_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    acceptance_deadline: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    room_location: Mapped[str | None] = mapped_column(String(120), nullable=True)
    timezone: Mapped[str | None] = mapped_column(String(64), nullable=True, default="UTC")
    cancellation_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    canceled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    canceled_by: Mapped[UUID | None] = mapped_column(Uuid, nullable=True)
    is_demo: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    __table_args__ = (
        UniqueConstraint("institution_id", "session_code", name="uq_group_session_code"),
    )

    def to_pydantic(self) -> DemoGroupSession:
        return DemoGroupSession(
            id=self.id,
            institution_id=self.institution_id,
            session_code=self.session_code,
            title=self.title,
            exam_id=self.exam_id,
            exam_title=self.exam_title,
            course_id=self.course_id,
            course_code=self.course_code,
            primary_invigilator_id=self.primary_invigilator_id,
            primary_invigilator_name=self.primary_invigilator_name,
            scheduled_start=_to_utc(self.scheduled_start),
            scheduled_end=_to_utc(self.scheduled_end),
            actual_start=_to_utc(self.actual_start),
            actual_end=_to_utc(self.actual_end),
            duration_minutes=self.duration_minutes,
            status=self.status,
            assignment_status=self.assignment_status,
            decline_reason=self.decline_reason,
            assigned_at=_to_utc(self.assigned_at),
            responded_at=_to_utc(self.responded_at),
            room_location=self.room_location,
            is_demo=self.is_demo,
            created_at=_to_utc(self.created_at),
        )


class DemoGroupSessionAssignmentHistoryRow(Base):
    """Persistent audit history of invigilator assignments, acceptances, declines, and reassignments."""

    __tablename__ = "group_session_assignment_history"

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True)
    institution_id: Mapped[UUID] = mapped_column(
        Uuid, ForeignKey("demo_institutions.id"), index=True, nullable=False
    )
    group_session_id: Mapped[UUID] = mapped_column(
        Uuid, ForeignKey("group_sessions.id", ondelete="CASCADE"), index=True, nullable=False
    )
    invigilator_id: Mapped[UUID] = mapped_column(
        Uuid, ForeignKey("demo_invigilators.id"), index=True, nullable=False
    )
    invigilator_name: Mapped[str] = mapped_column(String(120), nullable=False)
    assigned_by: Mapped[UUID | None] = mapped_column(Uuid, nullable=True)
    assigned_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False)
    responded_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    decline_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    def to_pydantic(self) -> DemoGroupSessionAssignmentHistory:
        return DemoGroupSessionAssignmentHistory(
            id=self.id,
            institution_id=self.institution_id,
            group_session_id=self.group_session_id,
            invigilator_id=self.invigilator_id,
            invigilator_name=self.invigilator_name,
            assigned_by=self.assigned_by,
            assigned_at=_to_utc(self.assigned_at),
            status=self.status,
            responded_at=_to_utc(self.responded_at),
            decline_reason=self.decline_reason,
            created_at=_to_utc(self.created_at),
        )


class DemoSessionParticipantRow(Base):
    """Persistent individual student participant within a group examination session."""

    __tablename__ = "session_participants"

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True)
    institution_id: Mapped[UUID] = mapped_column(
        Uuid, ForeignKey("demo_institutions.id"), index=True, nullable=False
    )
    group_session_id: Mapped[UUID] = mapped_column(
        Uuid, ForeignKey("group_sessions.id", ondelete="CASCADE"), index=True, nullable=False
    )
    student_id: Mapped[UUID] = mapped_column(
        Uuid, ForeignKey("demo_students.id"), index=True, nullable=False
    )
    student_name: Mapped[str] = mapped_column(String(120), nullable=False)
    student_number: Mapped[str] = mapped_column(String(32), nullable=False)
    join_time: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    leave_time: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    attendance_status: Mapped[str] = mapped_column(String(32), default="SCHEDULED", nullable=False)
    individual_monitoring_status: Mapped[str] = mapped_column(String(32), default="ACTIVE", nullable=False)
    individual_report_id: Mapped[UUID | None] = mapped_column(
        Uuid, ForeignKey("demo_reports.id", ondelete="SET NULL"), nullable=True
    )
    individual_report_code: Mapped[str | None] = mapped_column(String(64), nullable=True)
    compliance_score: Mapped[float] = mapped_column(Float, default=1.0, nullable=False)
    total_events: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    critical_events: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    is_demo: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    __table_args__ = (
        UniqueConstraint("group_session_id", "student_id", name="uq_group_participant_student"),
    )

    def to_pydantic(self) -> DemoSessionParticipant:
        return DemoSessionParticipant(
            id=self.id,
            institution_id=self.institution_id,
            group_session_id=self.group_session_id,
            student_id=self.student_id,
            student_name=self.student_name,
            student_number=self.student_number,
            join_time=_to_utc(self.join_time),
            leave_time=_to_utc(self.leave_time),
            attendance_status=self.attendance_status,
            individual_monitoring_status=self.individual_monitoring_status,
            individual_report_id=self.individual_report_id,
            individual_report_code=self.individual_report_code,
            compliance_score=self.compliance_score,
            total_events=self.total_events,
            critical_events=self.critical_events,
            is_demo=self.is_demo,
        )


class DemoStudentSessionEventRow(Base):
    """Persistent chronological AI telemetry event linked to individual student within group session."""

    __tablename__ = "student_session_events"

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True)
    institution_id: Mapped[UUID] = mapped_column(
        Uuid, ForeignKey("demo_institutions.id"), index=True, nullable=False
    )
    group_session_id: Mapped[UUID] = mapped_column(
        Uuid, ForeignKey("group_sessions.id", ondelete="CASCADE"), index=True, nullable=False
    )
    participant_id: Mapped[UUID] = mapped_column(
        Uuid, ForeignKey("session_participants.id", ondelete="CASCADE"), index=True, nullable=False
    )
    student_id: Mapped[UUID] = mapped_column(
        Uuid, ForeignKey("demo_students.id"), index=True, nullable=False
    )
    event_code: Mapped[str] = mapped_column(String(64), nullable=False)
    timestamp_offset_seconds: Mapped[float] = mapped_column(Float, nullable=False)
    wall_clock_time: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    category: Mapped[str] = mapped_column(String(64), nullable=False)
    severity: Mapped[str] = mapped_column(String(16), nullable=False)
    confidence: Mapped[float] = mapped_column(Float, nullable=False)
    bounding_box: Mapped[list[float] | None] = mapped_column(JSON, nullable=True)
    description: Mapped[str] = mapped_column(String(500), nullable=False)
    evidence_frame_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    is_demo: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    __table_args__ = (
        UniqueConstraint("institution_id", "event_code", name="uq_student_session_event_code"),
    )

    def to_pydantic(self) -> DemoStudentSessionEvent:
        return DemoStudentSessionEvent(
            id=self.id,
            institution_id=self.institution_id,
            group_session_id=self.group_session_id,
            participant_id=self.participant_id,
            student_id=self.student_id,
            event_code=self.event_code,
            timestamp_offset_seconds=self.timestamp_offset_seconds,
            wall_clock_time=_to_utc(self.wall_clock_time),
            category=self.category,
            severity=self.severity,
            confidence=self.confidence,
            bounding_box=self.bounding_box,
            description=self.description,
            evidence_frame_url=self.evidence_frame_url,
            is_demo=self.is_demo,
        )


class SessionLifecycleEventRow(Base):
    """Persistent audit trail for examination session lifecycle events."""

    __tablename__ = "session_lifecycle_events"

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True)
    institution_id: Mapped[UUID] = mapped_column(
        Uuid, ForeignKey("demo_institutions.id"), index=True, nullable=False
    )
    group_session_id: Mapped[UUID] = mapped_column(
        Uuid, ForeignKey("group_sessions.id", ondelete="CASCADE"), index=True, nullable=False
    )
    event_type: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    actor_id: Mapped[UUID | None] = mapped_column(Uuid, nullable=True)
    actor_role: Mapped[str | None] = mapped_column(String(64), nullable=True)
    actor_email: Mapped[str | None] = mapped_column(String(255), nullable=True)
    previous_values: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    new_values: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)



class ExamSessionAttendance(BaseModel):
    attendance_id: UUID = Field(default_factory=uuid4)
    institution_id: UUID
    session_id: UUID
    student_id: UUID
    university_student_uuid: str | None = None
    canonical_roll_number: str
    attendance_status: Literal[
        "NOT_STARTED",
        "PENDING_VERIFICATION",
        "PRESENT",
        "ABSENT",
        "REVIEW_REQUIRED",
        "NOT_APPLICABLE",
    ] = "NOT_STARTED"
    verification_method: str | None = None
    first_verified_at: datetime | None = None
    last_verified_at: datetime | None = None
    verification_confidence: float | None = None
    verification_observation_count: int = 0
    camera_source: str | None = None
    track_reference: str | None = None
    evidence_reference: str | None = None
    manually_reviewed_by: str | None = None
    manual_review_reason: str | None = None
    last_updated_at: datetime = Field(default_factory=lambda: datetime.now(UTC))


class ExamSessionAttendanceRow(Base):
    """Session-specific automated biometric attendance record."""

    __tablename__ = "exam_session_attendance"

    attendance_id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    institution_id: Mapped[UUID] = mapped_column(
        Uuid, ForeignKey("demo_institutions.id"), index=True, nullable=False
    )
    session_id: Mapped[UUID] = mapped_column(
        Uuid, ForeignKey("group_sessions.id", ondelete="CASCADE"), index=True, nullable=False
    )
    student_id: Mapped[UUID] = mapped_column(
        Uuid, ForeignKey("demo_students.id"), index=True, nullable=False
    )
    university_student_uuid: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    canonical_roll_number: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    attendance_status: Mapped[str] = mapped_column(String(32), default="NOT_STARTED", nullable=False)
    verification_method: Mapped[str | None] = mapped_column(String(64), nullable=True)
    first_verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    last_verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    verification_confidence: Mapped[float | None] = mapped_column(Float, nullable=True)
    verification_observation_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    camera_source: Mapped[str | None] = mapped_column(String(64), nullable=True)
    track_reference: Mapped[str | None] = mapped_column(String(64), nullable=True)
    evidence_reference: Mapped[str | None] = mapped_column(String(256), nullable=True)
    manually_reviewed_by: Mapped[str | None] = mapped_column(String(128), nullable=True)
    manual_review_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    last_updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(UTC), nullable=False
    )

    __table_args__ = (
        UniqueConstraint("session_id", "student_id", name="uq_session_student_attendance"),
    )

    def to_pydantic(self) -> ExamSessionAttendance:
        return ExamSessionAttendance(
            attendance_id=self.attendance_id,
            institution_id=self.institution_id,
            session_id=self.session_id,
            student_id=self.student_id,
            university_student_uuid=self.university_student_uuid,
            canonical_roll_number=self.canonical_roll_number,
            attendance_status=self.attendance_status,
            verification_method=self.verification_method,
            first_verified_at=_to_utc(self.first_verified_at),
            last_verified_at=_to_utc(self.last_verified_at),
            verification_confidence=self.verification_confidence,
            verification_observation_count=self.verification_observation_count,
            camera_source=self.camera_source,
            track_reference=self.track_reference,
            evidence_reference=self.evidence_reference,
            manually_reviewed_by=self.manually_reviewed_by,
            manual_review_reason=self.manual_review_reason,
            last_updated_at=_to_utc(self.last_updated_at) or datetime.now(UTC),
        )


class SessionTelemetryMetricsRow(Base):
    """Persisted frame-level AI surveillance telemetry counters per group session."""

    __tablename__ = "group_session_telemetry"

    group_session_id: Mapped[UUID] = mapped_column(
        Uuid, ForeignKey("group_sessions.id", ondelete="CASCADE"), primary_key=True
    )
    institution_id: Mapped[UUID] = mapped_column(
        Uuid, ForeignKey("demo_institutions.id"), index=True, nullable=False
    )
    total_frames_processed: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    raw_frame_detections_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    phone_frame_detections_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    gaze_deviation_frames_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    head_pose_deviation_frames_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    writing_at_desk_frames_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    camera_dropout_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    last_flushed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(UTC), nullable=False
    )
