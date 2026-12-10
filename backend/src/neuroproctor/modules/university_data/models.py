"""University Student Database SQLAlchemy ORM Models.

Completely isolated from NeuroProctor's operational database.
Stores institutional academic hierarchy, student records, photo imports,
biometric face templates, and enrollment audit trails.
"""

from __future__ import annotations

import uuid
from datetime import UTC, datetime
from sqlalchemy import (
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    LargeBinary,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class UniversityBase(DeclarativeBase):
    """Declarative base for isolated university student database."""


def _utcnow() -> datetime:
    return datetime.now(UTC)


class UniversityBatch(UniversityBase):
    __tablename__ = "university_batches"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    batch_code: Mapped[str] = mapped_column(String(32), unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(128), nullable=False)
    academic_year: Mapped[str] = mapped_column(String(16), nullable=False, default="2023")
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, onupdate=_utcnow, nullable=False)

    sections: Mapped[list[UniversitySection]] = relationship("UniversitySection", back_populates="batch", cascade="all, delete-orphan")
    students: Mapped[list[UniversityStudent]] = relationship("UniversityStudent", back_populates="batch")


class UniversityProgram(UniversityBase):
    __tablename__ = "university_programs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    program_code: Mapped[str] = mapped_column(String(32), unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(128), nullable=False)
    department: Mapped[str] = mapped_column(String(128), nullable=False, default="Computer Science")
    degree_level: Mapped[str] = mapped_column(String(32), nullable=False, default="Undergraduate")
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, onupdate=_utcnow, nullable=False)

    sections: Mapped[list[UniversitySection]] = relationship("UniversitySection", back_populates="program", cascade="all, delete-orphan")
    students: Mapped[list[UniversityStudent]] = relationship("UniversityStudent", back_populates="program")


class UniversitySection(UniversityBase):
    __tablename__ = "university_sections"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    section_code: Mapped[str] = mapped_column(String(16), nullable=False, index=True)
    batch_id: Mapped[str] = mapped_column(String(36), ForeignKey("university_batches.id"), nullable=False, index=True)
    program_id: Mapped[str] = mapped_column(String(36), ForeignKey("university_programs.id"), nullable=False, index=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, onupdate=_utcnow, nullable=False)

    __table_args__ = (
        UniqueConstraint("batch_id", "program_id", "section_code", name="uq_batch_prog_section"),
    )

    batch: Mapped[UniversityBatch] = relationship("UniversityBatch", back_populates="sections")
    program: Mapped[UniversityProgram] = relationship("UniversityProgram", back_populates="sections")
    students: Mapped[list[UniversityStudent]] = relationship("UniversityStudent", back_populates="section")


class UniversityStudent(UniversityBase):
    __tablename__ = "university_students"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    roll_number: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    full_name: Mapped[str] = mapped_column(String(128), nullable=False)
    email: Mapped[str] = mapped_column(String(128), unique=True, nullable=False)
    batch_id: Mapped[str] = mapped_column(String(36), ForeignKey("university_batches.id"), nullable=False, index=True)
    program_id: Mapped[str] = mapped_column(String(36), ForeignKey("university_programs.id"), nullable=False, index=True)
    section_id: Mapped[str] = mapped_column(String(36), ForeignKey("university_sections.id"), nullable=False, index=True)
    enrollment_status: Mapped[str] = mapped_column(String(32), default="ACTIVE", nullable=False)
    consent_recorded: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    retention_policy: Mapped[str] = mapped_column(String(64), default="ACADEMIC_DURATION_PLUS_1YR", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, onupdate=_utcnow, nullable=False)

    batch: Mapped[UniversityBatch] = relationship("UniversityBatch", back_populates="students")
    program: Mapped[UniversityProgram] = relationship("UniversityProgram", back_populates="students")
    section: Mapped[UniversitySection] = relationship("UniversitySection", back_populates="students")
    photos: Mapped[list[UniversityStudentPhoto]] = relationship("UniversityStudentPhoto", back_populates="student", cascade="all, delete-orphan")
    face_templates: Mapped[list[UniversityFaceTemplate]] = relationship("UniversityFaceTemplate", back_populates="student", cascade="all, delete-orphan")
    audit_logs: Mapped[list[UniversityEnrollmentAudit]] = relationship("UniversityEnrollmentAudit", back_populates="student", cascade="all, delete-orphan")


class UniversityStudentPhoto(UniversityBase):
    __tablename__ = "university_student_photos"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    student_id: Mapped[str] = mapped_column(String(36), ForeignKey("university_students.id"), nullable=False, index=True)
    original_filename: Mapped[str] = mapped_column(String(256), nullable=False)
    relative_storage_path: Mapped[str] = mapped_column(String(512), nullable=False)
    sha256_hash: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    upload_order_index: Mapped[int] = mapped_column(Integer, nullable=False)
    pose_type: Mapped[str] = mapped_column(String(32), nullable=False)
    yaw_ratio: Mapped[float | None] = mapped_column(Float, nullable=True)
    width: Mapped[int] = mapped_column(Integer, nullable=False)
    height: Mapped[int] = mapped_column(Integer, nullable=False)
    mime_type: Mapped[str] = mapped_column(String(32), default="image/jpeg", nullable=False)
    file_size_bytes: Mapped[int] = mapped_column(Integer, nullable=False)
    is_primary: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)

    student: Mapped[UniversityStudent] = relationship("UniversityStudent", back_populates="photos")
    face_template: Mapped[UniversityFaceTemplate | None] = relationship("UniversityFaceTemplate", back_populates="photo", uselist=False, cascade="all, delete-orphan")


class UniversityFaceTemplate(UniversityBase):
    __tablename__ = "university_face_templates"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    student_id: Mapped[str] = mapped_column(String(36), ForeignKey("university_students.id"), nullable=False, index=True)
    photo_id: Mapped[str] = mapped_column(String(36), ForeignKey("university_student_photos.id"), nullable=False, unique=True, index=True)
    embedding_data: Mapped[bytes] = mapped_column(LargeBinary, nullable=False)
    embedding_dim: Mapped[int] = mapped_column(Integer, default=512, nullable=False)
    model_name: Mapped[str] = mapped_column(String(64), default="ArcFace_ResNet50_w600k", nullable=False)
    l2_norm: Mapped[float] = mapped_column(Float, nullable=False)
    det_score: Mapped[float] = mapped_column(Float, nullable=False)
    bbox_json: Mapped[str] = mapped_column(Text, nullable=False)
    landmarks_json: Mapped[str] = mapped_column(Text, nullable=False)
    sharpness_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    template_status: Mapped[str] = mapped_column(String(32), default="ACTIVE", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)

    student: Mapped[UniversityStudent] = relationship("UniversityStudent", back_populates="face_templates")
    photo: Mapped[UniversityStudentPhoto] = relationship("UniversityStudentPhoto", back_populates="face_template")


class UniversityEnrollmentAudit(UniversityBase):
    __tablename__ = "university_enrollment_audit"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    student_id: Mapped[str] = mapped_column(String(36), ForeignKey("university_students.id"), nullable=False, index=True)
    action: Mapped[str] = mapped_column(String(64), nullable=False)
    operator_id: Mapped[str] = mapped_column(String(64), default="SYSTEM_ADMIN", nullable=False)
    details_json: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)

    student: Mapped[UniversityStudent] = relationship("UniversityStudent", back_populates="audit_logs")
