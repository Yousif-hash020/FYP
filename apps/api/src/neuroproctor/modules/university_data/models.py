"""University Student Database SQLAlchemy ORM Models.

Completely isolated from NeuroProctor's operational database.
Stores institutional academic hierarchy, student records, photo imports,
biometric face templates, and enrollment audit trails.
"""

from __future__ import annotations

import uuid
from datetime import UTC, datetime
from typing import Optional
from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    LargeBinary,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import declarative_base, relationship

UniversityBase = declarative_base()


def _utcnow() -> datetime:
    return datetime.now(UTC)


class UniversityBatch(UniversityBase):
    __tablename__ = "university_batches"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    batch_code = Column(String(32), unique=True, nullable=False, index=True)  # e.g., 'SP23'
    name = Column(String(128), nullable=False)  # e.g., 'Spring 2023'
    academic_year = Column(String(16), nullable=False, default="2023")
    is_active = Column(Boolean, default=True, nullable=False)
    created_at = Column(DateTime(timezone=True), default=_utcnow, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=_utcnow, onupdate=_utcnow, nullable=False)

    sections = relationship("UniversitySection", back_populates="batch", cascade="all, delete-orphan")
    students = relationship("UniversityStudent", back_populates="batch")


class UniversityProgram(UniversityBase):
    __tablename__ = "university_programs"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    program_code = Column(String(32), unique=True, nullable=False, index=True)  # e.g., 'BCS'
    name = Column(String(128), nullable=False)  # e.g., 'Bachelor of Science in Computer Science'
    department = Column(String(128), nullable=False, default="Computer Science")
    degree_level = Column(String(32), nullable=False, default="Undergraduate")
    is_active = Column(Boolean, default=True, nullable=False)
    created_at = Column(DateTime(timezone=True), default=_utcnow, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=_utcnow, onupdate=_utcnow, nullable=False)

    sections = relationship("UniversitySection", back_populates="program", cascade="all, delete-orphan")
    students = relationship("UniversityStudent", back_populates="program")


class UniversitySection(UniversityBase):
    __tablename__ = "university_sections"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    section_code = Column(String(16), nullable=False, index=True)  # e.g., 'C'
    batch_id = Column(String(36), ForeignKey("university_batches.id"), nullable=False, index=True)
    program_id = Column(String(36), ForeignKey("university_programs.id"), nullable=False, index=True)
    is_active = Column(Boolean, default=True, nullable=False)
    created_at = Column(DateTime(timezone=True), default=_utcnow, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=_utcnow, onupdate=_utcnow, nullable=False)

    __table_args__ = (
        UniqueConstraint("batch_id", "program_id", "section_code", name="uq_batch_prog_section"),
    )

    batch = relationship("UniversityBatch", back_populates="sections")
    program = relationship("UniversityProgram", back_populates="sections")
    students = relationship("UniversityStudent", back_populates="section")


class UniversityStudent(UniversityBase):
    __tablename__ = "university_students"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    roll_number = Column(String(64), unique=True, nullable=False, index=True)  # e.g., 'SP23-BCS-158'
    full_name = Column(String(128), nullable=False)
    email = Column(String(128), unique=True, nullable=False)
    batch_id = Column(String(36), ForeignKey("university_batches.id"), nullable=False, index=True)
    program_id = Column(String(36), ForeignKey("university_programs.id"), nullable=False, index=True)
    section_id = Column(String(36), ForeignKey("university_sections.id"), nullable=False, index=True)
    enrollment_status = Column(String(32), default="ACTIVE", nullable=False)  # ACTIVE, SUSPENDED, GRADUATED
    consent_recorded = Column(Boolean, default=True, nullable=False)
    retention_policy = Column(String(64), default="ACADEMIC_DURATION_PLUS_1YR", nullable=False)
    created_at = Column(DateTime(timezone=True), default=_utcnow, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=_utcnow, onupdate=_utcnow, nullable=False)

    batch = relationship("UniversityBatch", back_populates="students")
    program = relationship("UniversityProgram", back_populates="students")
    section = relationship("UniversitySection", back_populates="students")
    photos = relationship("UniversityStudentPhoto", back_populates="student", cascade="all, delete-orphan")
    face_templates = relationship("UniversityFaceTemplate", back_populates="student", cascade="all, delete-orphan")
    audit_logs = relationship("UniversityEnrollmentAudit", back_populates="student", cascade="all, delete-orphan")


class UniversityStudentPhoto(UniversityBase):
    __tablename__ = "university_student_photos"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    student_id = Column(String(36), ForeignKey("university_students.id"), nullable=False, index=True)
    original_filename = Column(String(256), nullable=False)
    relative_storage_path = Column(String(512), nullable=False)  # relative to university_media
    sha256_hash = Column(String(64), nullable=False, index=True)
    upload_order_index = Column(Integer, nullable=False)  # 1..9 upload sequence
    pose_type = Column(String(32), nullable=False)  # FRONTAL, ANGLE_LEFT, ANGLE_RIGHT
    yaw_ratio = Column(Float, nullable=True)
    width = Column(Integer, nullable=False)
    height = Column(Integer, nullable=False)
    mime_type = Column(String(32), default="image/jpeg", nullable=False)
    file_size_bytes = Column(Integer, nullable=False)
    is_primary = Column(Boolean, default=False, nullable=False)
    created_at = Column(DateTime(timezone=True), default=_utcnow, nullable=False)

    student = relationship("UniversityStudent", back_populates="photos")
    face_template = relationship("UniversityFaceTemplate", back_populates="photo", uselist=False, cascade="all, delete-orphan")


class UniversityFaceTemplate(UniversityBase):
    __tablename__ = "university_face_templates"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    student_id = Column(String(36), ForeignKey("university_students.id"), nullable=False, index=True)
    photo_id = Column(String(36), ForeignKey("university_student_photos.id"), nullable=False, unique=True, index=True)
    embedding_data = Column(LargeBinary, nullable=False)  # 512 float32 = 2048 bytes
    embedding_dim = Column(Integer, default=512, nullable=False)
    model_name = Column(String(64), default="ArcFace_ResNet50_w600k", nullable=False)
    l2_norm = Column(Float, nullable=False)
    det_score = Column(Float, nullable=False)
    bbox_json = Column(Text, nullable=False)  # [x1, y1, x2, y2]
    landmarks_json = Column(Text, nullable=False)  # 5-point canonical landmarks
    sharpness_score = Column(Float, nullable=True)
    template_status = Column(String(32), default="ACTIVE", nullable=False)  # ACTIVE, TEST_HELD_OUT, ARCHIVED
    created_at = Column(DateTime(timezone=True), default=_utcnow, nullable=False)

    student = relationship("UniversityStudent", back_populates="face_templates")
    photo = relationship("UniversityStudentPhoto", back_populates="face_template")


class UniversityEnrollmentAudit(UniversityBase):
    __tablename__ = "university_enrollment_audit"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    student_id = Column(String(36), ForeignKey("university_students.id"), nullable=False, index=True)
    action = Column(String(64), nullable=False)  # PHOTO_IMPORTED, FACE_ENROLLED, TEMPLATE_VERIFIED
    operator_id = Column(String(64), default="SYSTEM_ADMIN", nullable=False)
    details_json = Column(Text, nullable=False)
    created_at = Column(DateTime(timezone=True), default=_utcnow, nullable=False)

    student = relationship("UniversityStudent", back_populates="audit_logs")
