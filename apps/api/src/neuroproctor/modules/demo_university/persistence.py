"""Database Persistence Manager for Demo University and RAG Knowledge Base.

Provides transactional session management, idempotent seeding, restart recovery,
and strict demo/production data isolation across PostgreSQL and SQLite backends.
"""

from __future__ import annotations

import logging
from collections.abc import Generator
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from uuid import UUID, uuid4

from sqlalchemy import create_engine, delete, func, select, text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

from neuroproctor.common.config import get_settings
from neuroproctor.common.database import Base
from neuroproctor.modules.demo_university.models import (
    DemoAdministrator,
    DemoAdministratorRow,
    DemoAIEvent,
    DemoAIEventRow,
    DemoCourse,
    DemoCourseRow,
    DemoExam,
    DemoExamRow,
    DemoGroupSession,
    DemoGroupSessionRow,
    DemoInstitutionRow,
    DemoInvigilator,
    DemoInvigilatorRow,
    DemoKnowledgeDoc,
    DemoReport,
    DemoReportRow,
    DemoSession,
    DemoSessionParticipant,
    DemoSessionParticipantRow,
    DemoSessionRow,
    DemoStudent,
    DemoStudentRow,
    DemoStudentSessionEvent,
    DemoStudentSessionEventRow,
    SessionLifecycleEventRow,
    ExamSessionAttendanceRow,
    ExamSessionAttendance,
    RAGKnowledgeChunkRow,
    RAGKnowledgeDocRow,
)
from neuroproctor.modules.identity.admin_models import (
    AdminAuditLogRow,
    AdminCredentialRow,
    AuthSessionRow,
)
from neuroproctor.modules.invigilators.models import (
    InvigilatorCredentialRow,
    InvigilatorInvitationRow,
)
from neuroproctor.modules.rag.contracts import DocumentChunk

logger = logging.getLogger("neuroproctor.persistence")

ROOT_DIR = Path(__file__).resolve().parents[6]
DEFAULT_SQLITE_PATH = ROOT_DIR / "artifacts" / "neuroproctor_persistent.db"


class DatabaseManager:
    """Manages persistent database operations for Demo University & RAG."""

    _instance: DatabaseManager | None = None

    def __init__(self, db_url: str | None = None) -> None:
        self.engine: Engine = self._create_resilient_engine(db_url)
        self.SessionLocal = sessionmaker(
            bind=self.engine, autoflush=False, autocommit=False, expire_on_commit=False
        )
        self.init_db()

    @classmethod
    def get_instance(cls, db_url: str | None = None) -> DatabaseManager:
        if cls._instance is None:
            cls._instance = DatabaseManager(db_url)
        return cls._instance

    @classmethod
    def reset_instance(cls) -> None:
        """For testing: resets the singleton instance."""
        if cls._instance is not None:
            cls._instance.engine.dispose()
            cls._instance = None

    def _create_resilient_engine(self, override_url: str | None = None) -> Engine:
        """Creates an engine with strict environment-aware production failover rules."""
        if override_url:
            return create_engine(override_url, hide_parameters=True)

        import os
        settings = get_settings()
        env = os.environ.get("NEUROPROCTOR_ENVIRONMENT", os.environ.get("APP_ENV", settings.environment)).lower()
        is_production = env in ("production", "staging")

        pg_url = None
        if settings.authorization_database_url is not None:
            raw_url = settings.authorization_database_url.get_secret_value()
            pg_url = raw_url.replace("postgresql+asyncpg://", "postgresql://")
        elif os.environ.get("DATABASE_URL"):
            raw_url = os.environ["DATABASE_URL"]
            pg_url = raw_url.replace("postgresql+asyncpg://", "postgresql://")

        # 1. STRICT PRODUCTION ENFORCEMENT
        if is_production:
            if not pg_url or not pg_url.startswith("postgresql"):
                raise RuntimeError(
                    f"PRODUCTION_DB_CONFIG_ERROR: Environment '{env}' requires an explicitly configured PostgreSQL DATABASE_URL. Silent fallback to SQLite is strictly forbidden in production."
                )
            try:
                prod_engine = create_engine(
                    pg_url,
                    connect_args={"connect_timeout": 3},
                    pool_pre_ping=True,
                    hide_parameters=True,
                )
                with prod_engine.connect() as conn:
                    conn.execute(text("SELECT 1"))
                logger.info("Connected successfully to production PostgreSQL database: %s", prod_engine.url.render_as_string(hide_password=True))
                return prod_engine
            except Exception as exc:
                raise RuntimeError(
                    f"PRODUCTION_DB_CONNECTION_FAILURE: Failed to connect to production PostgreSQL at {pg_url}. Startup halted. Silent fallback to SQLite is strictly forbidden: {exc}"
                ) from exc

        # 2. DEVELOPMENT & TEST MODE
        if pg_url and pg_url.startswith("postgresql"):
            try:
                test_engine = create_engine(
                    pg_url,
                    connect_args={"connect_timeout": 2},
                    pool_pre_ping=True,
                    hide_parameters=True,
                )
                with test_engine.connect() as conn:
                    conn.execute(text("SELECT 1"))
                logger.info("Connected successfully to PostgreSQL database: %s", test_engine.url.render_as_string(hide_password=True))
                return test_engine
            except Exception as exc:
                logger.warning(
                    "PostgreSQL connection unavailable (%s); explicitly falling back to durable SQLite for development.",
                    exc,
                )

        DEFAULT_SQLITE_PATH.parent.mkdir(parents=True, exist_ok=True)
        sqlite_url = f"sqlite:///{DEFAULT_SQLITE_PATH.as_posix()}"
        logger.info("Using persistent SQLite database at: %s", DEFAULT_SQLITE_PATH)
        return create_engine(
            sqlite_url,
            connect_args={"check_same_thread": False},
            hide_parameters=True,
        )

    @property
    def active_database_type(self) -> str:
        return "postgresql" if self.engine.url.drivername.startswith("postgres") else "sqlite"

    @property
    def is_production_safe(self) -> bool:
        return self.active_database_type == "postgresql"

    @property
    def active_database_info(self) -> dict[str, Any]:
        return {
            "engine": self.active_database_type,
            "url": self.engine.url.render_as_string(hide_password=True),
            "is_production_safe": self.is_production_safe,
            "file_path": str(DEFAULT_SQLITE_PATH) if self.active_database_type == "sqlite" else None,
        }

    DEMO_TABLES = [
        DemoInstitutionRow.__table__,
        DemoStudentRow.__table__,
        DemoInvigilatorRow.__table__,
        DemoAdministratorRow.__table__,
        DemoCourseRow.__table__,
        DemoExamRow.__table__,
        DemoSessionRow.__table__,
        DemoAIEventRow.__table__,
        DemoReportRow.__table__,
        RAGKnowledgeDocRow.__table__,
        RAGKnowledgeChunkRow.__table__,
        DemoGroupSessionRow.__table__,
        DemoSessionParticipantRow.__table__,
        DemoStudentSessionEventRow.__table__,
        AdminCredentialRow.__table__,
        AdminAuditLogRow.__table__,
        AuthSessionRow.__table__,
        InvigilatorCredentialRow.__table__,
        InvigilatorInvitationRow.__table__,
        SessionLifecycleEventRow.__table__,
        ExamSessionAttendanceRow.__table__,
    ]

    def init_db(self) -> None:
        """Creates all demo and RAG tables if they do not exist."""
        Base.metadata.create_all(self.engine, tables=self.DEMO_TABLES)
        self._ensure_schema_migrations()

    def _ensure_schema_migrations(self) -> None:
        """Safely ensures all required columns exist in SQLite/Postgres tables."""
        try:
            with self.engine.begin() as conn:
                res = conn.exec_driver_sql("PRAGMA table_info(demo_students)").fetchall()
                col_names = [r[1] for r in res]
                if "face_encoding" not in col_names:
                    conn.exec_driver_sql("ALTER TABLE demo_students ADD COLUMN face_encoding TEXT")
                    logger.info("Migrated schema: added face_encoding to demo_students table")

                # Ensure group_sessions columns
                gs_res = conn.exec_driver_sql("PRAGMA table_info(group_sessions)").fetchall()
                gs_cols = [r[1] for r in gs_res]
                if "cancellation_reason" not in gs_cols:
                    conn.exec_driver_sql("ALTER TABLE group_sessions ADD COLUMN cancellation_reason TEXT")
                    logger.info("Migrated schema: added cancellation_reason to group_sessions")
                if "canceled_at" not in gs_cols:
                    conn.exec_driver_sql("ALTER TABLE group_sessions ADD COLUMN canceled_at TIMESTAMP")
                    logger.info("Migrated schema: added canceled_at to group_sessions")
                if "canceled_by" not in gs_cols:
                    conn.exec_driver_sql("ALTER TABLE group_sessions ADD COLUMN canceled_by CHAR(32)")
                    logger.info("Migrated schema: added canceled_by to group_sessions")

                # Ensure session_lifecycle_events table
                conn.exec_driver_sql("""
                    CREATE TABLE IF NOT EXISTS session_lifecycle_events (
                        id CHAR(32) PRIMARY KEY,
                        institution_id CHAR(32) NOT NULL,
                        group_session_id CHAR(32) NOT NULL,
                        event_type VARCHAR(64) NOT NULL,
                        actor_id CHAR(32),
                        actor_role VARCHAR(64),
                        actor_email VARCHAR(255),
                        previous_values JSON,
                        new_values JSON,
                        reason TEXT,
                        created_at TIMESTAMP NOT NULL
                    )
                """)
        except Exception as exc:
            logger.debug("Schema migration notice: %s", exc)

    @contextmanager
    def session_scope(self) -> Generator[Session, None, None]:
        """Transactional scope context manager."""
        session: Session = self.SessionLocal()
        try:
            yield session
            session.commit()
        except Exception:
            session.rollback()
            raise
        finally:
            session.close()

    # --------------------------------------------------------------------------
    # Demo University Existence & Queries
    # --------------------------------------------------------------------------

    def has_demo_data(self, institution_id: UUID | None = None) -> bool:
        """Checks if demo session records exist in the database."""
        with self.session_scope() as session:
            stmt = select(func.count(DemoSessionRow.id)).where(DemoSessionRow.is_demo.is_(True))
            if institution_id:
                stmt = stmt.where(DemoSessionRow.institution_id == institution_id)
            count = session.scalar(stmt)
            return (count or 0) > 0

    def ensure_institution(self, institution_id: UUID, code: str, name: str) -> None:
        """Ensures the demo institution record exists."""
        with self.session_scope() as session:
            inst = session.get(DemoInstitutionRow, institution_id)
            if not inst:
                inst = DemoInstitutionRow(
                    id=institution_id,
                    code=code,
                    display_name=name,
                    is_demo=True,
                    created_at=datetime.now(UTC),
                )
                session.add(inst)

    def save_all_demo_data(
        self,
        institution_id: UUID,
        students: list[DemoStudent],
        invigilators: list[DemoInvigilator],
        admins: list[DemoAdministrator],
        courses: list[DemoCourse],
        exams: list[DemoExam],
        sessions: list[DemoSession],
        events: list[DemoAIEvent],
        reports: list[DemoReport],
        knowledge_docs: list[DemoKnowledgeDoc],
    ) -> dict[str, int]:
        """Atomically and idempotently persists the complete demo dataset."""
        self.ensure_institution(institution_id, "DEMO_UNIV", "NeuroProctor Demo University")

        with self.session_scope() as session:
            # 1. Students
            existing_student_nums = {
                r.student_number
                for r in session.scalars(
                    select(DemoStudentRow).where(DemoStudentRow.institution_id == institution_id)
                ).all()
            }
            for s in students:
                if s.student_number not in existing_student_nums:
                    session.add(
                        DemoStudentRow(
                            id=s.id,
                            institution_id=institution_id,
                            student_number=s.student_number,
                            full_name=s.full_name,
                            email=s.email,
                            department=s.department,
                            program=s.program,
                            year_of_study=s.year_of_study,
                            biometric_enrolled=s.biometric_enrolled,
                            compliance_rating=s.compliance_rating,
                            enrolled_at=s.enrolled_at,
                            is_demo=True,
                        )
                    )
                    existing_student_nums.add(s.student_number)

            # 2. Invigilators
            existing_invig_nums = {
                r.staff_number
                for r in session.scalars(
                    select(DemoInvigilatorRow).where(DemoInvigilatorRow.institution_id == institution_id)
                ).all()
            }
            for inv in invigilators:
                if inv.staff_number not in existing_invig_nums:
                    session.add(
                        DemoInvigilatorRow(
                            id=inv.id,
                            institution_id=institution_id,
                            staff_number=inv.staff_number,
                            full_name=inv.full_name,
                            email=inv.email,
                            department=inv.department,
                            assigned_exams_count=inv.assigned_exams_count,
                            is_demo=True,
                        )
                    )
                    existing_invig_nums.add(inv.staff_number)

            # Ensure linked invigilator credentials exist
            existing_invig_creds = {
                r.email.lower(): r
                for r in session.scalars(
                    select(InvigilatorCredentialRow).where(InvigilatorCredentialRow.institution_id == institution_id)
                ).all()
            }
            now = datetime.now(UTC)
            for inv in invigilators:
                inv_email_lower = inv.email.lower()
                if inv_email_lower not in existing_invig_creds:
                    new_cred = InvigilatorCredentialRow(
                        id=uuid4(),
                        invigilator_id=inv.id,
                        institution_id=institution_id,
                        staff_number=inv.staff_number,
                        email=inv.email,
                        password_hash=None,
                        full_name=inv.full_name,
                        department=inv.department,
                        role="invigilator",
                        status="INVITED",
                        failed_attempts=0,
                        created_at=now,
                        updated_at=now,
                    )
                    session.add(new_cred)
                    existing_invig_creds[inv_email_lower] = new_cred
                else:
                    # Keep foreign key reference in sync if demo_invigilators were re-seeded
                    existing_cred = existing_invig_creds[inv_email_lower]
                    if existing_cred.invigilator_id != inv.id:
                        existing_cred.invigilator_id = inv.id

            # 3. Admins
            existing_admin_nums = {
                r.staff_number
                for r in session.scalars(
                    select(DemoAdministratorRow).where(DemoAdministratorRow.institution_id == institution_id)
                ).all()
            }
            for adm in admins:
                if adm.staff_number not in existing_admin_nums:
                    session.add(
                        DemoAdministratorRow(
                            id=adm.id,
                            institution_id=institution_id,
                            staff_number=adm.staff_number,
                            full_name=adm.full_name,
                            email=adm.email,
                            role=adm.role,
                            is_demo=True,
                        )
                    )
                    existing_admin_nums.add(adm.staff_number)

            # 4. Courses
            existing_course_codes = {
                r.code
                for r in session.scalars(
                    select(DemoCourseRow).where(DemoCourseRow.institution_id == institution_id)
                ).all()
            }
            for c in courses:
                if c.code not in existing_course_codes:
                    session.add(
                        DemoCourseRow(
                            id=c.id,
                            institution_id=institution_id,
                            code=c.code,
                            name=c.name,
                            department=c.department,
                            credits=c.credits,
                            term=c.term,
                            is_demo=True,
                        )
                    )
                    existing_course_codes.add(c.code)

            # 5. Exams
            existing_exam_keys = {
                (r.course_code, r.title)
                for r in session.scalars(
                    select(DemoExamRow).where(DemoExamRow.institution_id == institution_id)
                ).all()
            }
            for e in exams:
                if (e.course_code, e.title) not in existing_exam_keys:
                    session.add(
                        DemoExamRow(
                            id=e.id,
                            institution_id=institution_id,
                            course_id=e.course_id,
                            course_code=e.course_code,
                            title=e.title,
                            duration_minutes=e.duration_minutes,
                            scheduled_start=e.scheduled_start,
                            scheduled_end=e.scheduled_end,
                            invigilator_id=e.invigilator_id,
                            invigilator_name=e.invigilator_name,
                            ruleset=e.ruleset,
                            status=e.status,
                            is_demo=True,
                        )
                    )
                    existing_exam_keys.add((e.course_code, e.title))

            # 6. Sessions
            existing_session_codes = {
                r.session_code
                for r in session.scalars(
                    select(DemoSessionRow).where(DemoSessionRow.institution_id == institution_id)
                ).all()
            }
            for sess in sessions:
                if sess.session_code not in existing_session_codes:
                    session.add(
                        DemoSessionRow(
                            id=sess.id,
                            institution_id=institution_id,
                            session_code=sess.session_code,
                            exam_id=sess.exam_id,
                            exam_title=sess.exam_title,
                            course_code=sess.course_code,
                            student_id=sess.student_id,
                            student_name=sess.student_name,
                            student_number=sess.student_number,
                            invigilator_id=sess.invigilator_id,
                            invigilator_name=sess.invigilator_name,
                            scenario_type=sess.scenario_type,
                            status=sess.status,
                            start_time=sess.start_time,
                            end_time=sess.end_time,
                            duration_seconds=sess.duration_seconds,
                            total_events=sess.total_events,
                            critical_events=sess.critical_events,
                            compliance_score=sess.compliance_score,
                            video_url=sess.video_url,
                            video_duration_seconds=sess.video_duration_seconds,
                            human_review_status=sess.human_review_status,
                            human_decision_notes=sess.human_decision_notes,
                            is_demo=True,
                        )
                    )
                    existing_session_codes.add(sess.session_code)

            # 7. AI Events
            existing_event_codes = {
                r.event_code
                for r in session.scalars(
                    select(DemoAIEventRow).where(DemoAIEventRow.institution_id == institution_id)
                ).all()
            }
            for ev in events:
                if ev.event_code not in existing_event_codes:
                    session.add(
                        DemoAIEventRow(
                            id=ev.id,
                            institution_id=institution_id,
                            event_code=ev.event_code,
                            session_id=ev.session_id,
                            timestamp_offset_seconds=ev.timestamp_offset_seconds,
                            wall_clock_time=ev.wall_clock_time,
                            category=ev.category,
                            severity=ev.severity,
                            confidence=ev.confidence,
                            bounding_box=ev.bounding_box,
                            description=ev.description,
                            evidence_frame_url=ev.evidence_frame_url,
                            is_demo=True,
                        )
                    )
                    existing_event_codes.add(ev.event_code)

            # 8. Reports
            existing_report_codes = {
                r.report_code
                for r in session.scalars(
                    select(DemoReportRow).where(DemoReportRow.institution_id == institution_id)
                ).all()
            }
            for rep in reports:
                if rep.report_code not in existing_report_codes:
                    session.add(
                        DemoReportRow(
                            id=rep.id,
                            institution_id=institution_id,
                            report_code=rep.report_code,
                            session_id=rep.session_id,
                            student_id=rep.student_id,
                            student_name=rep.student_name,
                            exam_id=rep.exam_id,
                            exam_title=rep.exam_title,
                            generated_at=rep.generated_at,
                            sections=rep.sections,
                            ai_summary=rep.ai_summary,
                            compliance_score=rep.compliance_score,
                            human_status=rep.human_status,
                            is_demo=True,
                        )
                    )
                    existing_report_codes.add(rep.report_code)

            # 9. Knowledge Docs
            existing_doc_ids = {
                r.doc_id
                for r in session.scalars(
                    select(RAGKnowledgeDocRow).where(RAGKnowledgeDocRow.institution_id == institution_id)
                ).all()
            }
            for doc in knowledge_docs:
                if doc.doc_id not in existing_doc_ids:
                    session.add(
                        RAGKnowledgeDocRow(
                            id=doc.id,
                            institution_id=institution_id,
                            doc_id=doc.doc_id,
                            title=doc.title,
                            category=doc.category,
                            scope=doc.scope,
                            content=doc.content,
                            version=doc.version,
                            last_updated=doc.last_updated,
                            is_demo=True,
                        )
                    )
                    existing_doc_ids.add(doc.doc_id)

        return self.get_stats(institution_id)

    def load_all_demo_data(self, institution_id: UUID) -> dict[str, list]:
        """Loads all persisted demo records from the database into memory."""
        with self.session_scope() as session:
            students = [
                r.to_pydantic()
                for r in session.scalars(
                    select(DemoStudentRow).where(
                        DemoStudentRow.institution_id == institution_id,
                        DemoStudentRow.is_demo.is_(True),
                    )
                ).all()
            ]
            invigilators = [
                r.to_pydantic()
                for r in session.scalars(
                    select(DemoInvigilatorRow).where(
                        DemoInvigilatorRow.institution_id == institution_id,
                        DemoInvigilatorRow.is_demo.is_(True),
                    )
                ).all()
            ]
            admins = [
                r.to_pydantic()
                for r in session.scalars(
                    select(DemoAdministratorRow).where(
                        DemoAdministratorRow.institution_id == institution_id,
                        DemoAdministratorRow.is_demo.is_(True),
                    )
                ).all()
            ]
            courses = [
                r.to_pydantic()
                for r in session.scalars(
                    select(DemoCourseRow).where(
                        DemoCourseRow.institution_id == institution_id,
                        DemoCourseRow.is_demo.is_(True),
                    )
                ).all()
            ]
            exams = [
                r.to_pydantic()
                for r in session.scalars(
                    select(DemoExamRow).where(
                        DemoExamRow.institution_id == institution_id,
                        DemoExamRow.is_demo.is_(True),
                    )
                ).all()
            ]
            sessions = [
                r.to_pydantic()
                for r in session.scalars(
                    select(DemoSessionRow)
                    .where(
                        DemoSessionRow.institution_id == institution_id,
                        DemoSessionRow.is_demo.is_(True),
                    )
                    .order_by(DemoSessionRow.session_code)
                ).all()
            ]
            events = [
                r.to_pydantic()
                for r in session.scalars(
                    select(DemoAIEventRow)
                    .where(
                        DemoAIEventRow.institution_id == institution_id,
                        DemoAIEventRow.is_demo.is_(True),
                    )
                    .order_by(DemoAIEventRow.wall_clock_time)
                ).all()
            ]
            reports = [
                r.to_pydantic()
                for r in session.scalars(
                    select(DemoReportRow).where(
                        DemoReportRow.institution_id == institution_id,
                        DemoReportRow.is_demo.is_(True),
                    )
                ).all()
            ]
            docs = [
                r.to_pydantic()
                for r in session.scalars(
                    select(RAGKnowledgeDocRow).where(
                        RAGKnowledgeDocRow.institution_id == institution_id,
                        RAGKnowledgeDocRow.is_demo.is_(True),
                    )
                ).all()
            ]

        return {
            "students": students,
            "invigilators": invigilators,
            "admins": admins,
            "courses": courses,
            "exams": exams,
            "sessions": sessions,
            "events": events,
            "reports": reports,
            "knowledge_docs": docs,
        }

    def reset_demo_data(self, institution_id: UUID) -> None:
        """Deletes ONLY records where is_demo = True for the demo institution."""
        with self.session_scope() as session:
            # Delete in child-to-parent order to respect foreign key constraints
            # 1. Group Session entities
            session.execute(
                delete(DemoStudentSessionEventRow).where(
                    DemoStudentSessionEventRow.institution_id == institution_id,
                    DemoStudentSessionEventRow.is_demo.is_(True),
                )
            )
            session.execute(
                delete(DemoSessionParticipantRow).where(
                    DemoSessionParticipantRow.institution_id == institution_id,
                    DemoSessionParticipantRow.is_demo.is_(True),
                )
            )
            session.execute(
                delete(DemoGroupSessionRow).where(
                    DemoGroupSessionRow.institution_id == institution_id,
                    DemoGroupSessionRow.is_demo.is_(True),
                )
            )
            # 2. Historical Individual Sessions and Reports
            session.execute(
                delete(DemoReportRow).where(
                    DemoReportRow.institution_id == institution_id,
                    DemoReportRow.is_demo.is_(True),
                )
            )
            session.execute(
                delete(DemoAIEventRow).where(
                    DemoAIEventRow.institution_id == institution_id,
                    DemoAIEventRow.is_demo.is_(True),
                )
            )
            session.execute(
                delete(DemoSessionRow).where(
                    DemoSessionRow.institution_id == institution_id,
                    DemoSessionRow.is_demo.is_(True),
                )
            )
            session.execute(
                delete(DemoExamRow).where(
                    DemoExamRow.institution_id == institution_id,
                    DemoExamRow.is_demo.is_(True),
                )
            )
            session.execute(
                delete(DemoCourseRow).where(
                    DemoCourseRow.institution_id == institution_id,
                    DemoCourseRow.is_demo.is_(True),
                )
            )
            session.execute(
                delete(DemoAdministratorRow).where(
                    DemoAdministratorRow.institution_id == institution_id,
                    DemoAdministratorRow.is_demo.is_(True),
                )
            )
            session.execute(
                delete(DemoInvigilatorRow).where(
                    DemoInvigilatorRow.institution_id == institution_id,
                    DemoInvigilatorRow.is_demo.is_(True),
                )
            )
            session.execute(
                delete(DemoStudentRow).where(
                    DemoStudentRow.institution_id == institution_id,
                    DemoStudentRow.is_demo.is_(True),
                )
            )
            session.execute(
                delete(RAGKnowledgeChunkRow).where(
                    RAGKnowledgeChunkRow.institution_id == institution_id,
                    RAGKnowledgeChunkRow.is_demo.is_(True),
                )
            )
            session.execute(
                delete(RAGKnowledgeDocRow).where(
                    RAGKnowledgeDocRow.institution_id == institution_id,
                    RAGKnowledgeDocRow.is_demo.is_(True),
                )
            )

    def get_stats(self, institution_id: UUID | None = None) -> dict[str, int]:
        """Returns entity counts from the database."""
        with self.session_scope() as session:
            def _count(model: Any) -> int:
                stmt = select(func.count(model.id)).where(model.is_demo.is_(True))
                if institution_id:
                    stmt = stmt.where(model.institution_id == institution_id)
                return session.scalar(stmt) or 0

            return {
                "students": _count(DemoStudentRow),
                "invigilators": _count(DemoInvigilatorRow),
                "admins": _count(DemoAdministratorRow),
                "courses": _count(DemoCourseRow),
                "exams": _count(DemoExamRow),
                "sessions": _count(DemoSessionRow),
                "events": _count(DemoAIEventRow),
                "reports": _count(DemoReportRow),
                "knowledge_docs": _count(RAGKnowledgeDocRow),
            }

    # --------------------------------------------------------------------------
    # RAG Chunks & Embeddings Persistence
    # --------------------------------------------------------------------------

    def save_rag_chunks(self, chunks: list[DocumentChunk]) -> int:
        """Persists document chunks and their 3072-dimensional embeddings."""
        with self.session_scope() as session:
            saved = 0
            for c in chunks:
                existing = session.get(RAGKnowledgeChunkRow, c.id)
                if not existing:
                    row = RAGKnowledgeChunkRow(
                        id=c.id,
                        institution_id=c.institution_id,
                        doc_id=c.doc_id,
                        chunk_index=c.chunk_index,
                        title=c.title,
                        category=c.category,
                        scope=c.scope,
                        content=c.content,
                        embedding=c.embedding,
                        is_demo=c.is_demo,
                        created_at=c.created_at,
                    )
                    session.add(row)
                    saved += 1
                else:
                    if c.embedding is not None and existing.embedding is None:
                        existing.embedding = c.embedding
            return saved

    def load_rag_chunks(self, institution_id: UUID | None = None) -> list[DocumentChunk]:
        """Loads chunks with embeddings from the database."""
        with self.session_scope() as session:
            stmt = select(RAGKnowledgeChunkRow)
            if institution_id:
                stmt = stmt.where(RAGKnowledgeChunkRow.institution_id == institution_id)
            rows = session.scalars(stmt).all()
            return [
                DocumentChunk(
                    id=r.id,
                    doc_id=r.doc_id,
                    chunk_index=r.chunk_index,
                    title=r.title,
                    category=r.category,
                    scope=r.scope,  # type: ignore[arg-type]
                    institution_id=r.institution_id,
                    is_demo=r.is_demo,
                    content=r.content,
                    embedding=r.embedding,
                    created_at=r.created_at,
                )
                for r in rows
            ]

    def has_rag_chunks(self, institution_id: UUID | None = None) -> bool:
        """Checks if persisted RAG chunks exist in the database."""
        with self.session_scope() as session:
            stmt = select(func.count(RAGKnowledgeChunkRow.id))
            if institution_id:
                stmt = stmt.where(RAGKnowledgeChunkRow.institution_id == institution_id)
            return (session.scalar(stmt) or 0) > 0

    # =========================================================================
    # Group-Based Examination Session Operations
    # =========================================================================

    def save_group_session(self, group_session: DemoGroupSession) -> DemoGroupSession:
        """Persists a group examination session idempotently."""
        with self.session_scope() as session:
            existing = session.get(DemoGroupSessionRow, group_session.id)
            if existing is None:
                row = DemoGroupSessionRow(
                    id=group_session.id,
                    institution_id=group_session.institution_id,
                    session_code=group_session.session_code,
                    title=group_session.title,
                    exam_id=group_session.exam_id,
                    exam_title=group_session.exam_title,
                    course_id=group_session.course_id,
                    course_code=group_session.course_code,
                    primary_invigilator_id=group_session.primary_invigilator_id,
                    primary_invigilator_name=group_session.primary_invigilator_name,
                    scheduled_start=group_session.scheduled_start,
                    scheduled_end=group_session.scheduled_end,
                    actual_start=group_session.actual_start,
                    actual_end=group_session.actual_end,
                    duration_minutes=group_session.duration_minutes,
                    status=group_session.status,
                    is_demo=group_session.is_demo,
                    created_at=group_session.created_at,
                )
                session.add(row)
        return group_session

    def add_session_participant(self, participant: DemoSessionParticipant) -> DemoSessionParticipant:
        """Enrolls a student participant into a group examination session."""
        with self.session_scope() as session:
            existing = session.scalar(
                select(DemoSessionParticipantRow).where(
                    DemoSessionParticipantRow.group_session_id == participant.group_session_id,
                    DemoSessionParticipantRow.student_id == participant.student_id,
                )
            )
            if existing is None:
                row = DemoSessionParticipantRow(
                    id=participant.id,
                    institution_id=participant.institution_id,
                    group_session_id=participant.group_session_id,
                    student_id=participant.student_id,
                    student_name=participant.student_name,
                    student_number=participant.student_number,
                    join_time=participant.join_time,
                    leave_time=participant.leave_time,
                    attendance_status=participant.attendance_status,
                    individual_monitoring_status=participant.individual_monitoring_status,
                    individual_report_id=participant.individual_report_id,
                    individual_report_code=participant.individual_report_code,
                    compliance_score=participant.compliance_score,
                    total_events=participant.total_events,
                    critical_events=participant.critical_events,
                    is_demo=participant.is_demo,
                )
                session.add(row)
            else:
                return existing.to_pydantic()
        return participant

    def record_student_event(self, event: DemoStudentSessionEvent) -> DemoStudentSessionEvent:
        """Records an AI telemetry event for an individual student in a group session."""
        with self.session_scope() as session:
            existing = session.scalar(
                select(DemoStudentSessionEventRow).where(
                    DemoStudentSessionEventRow.institution_id == event.institution_id,
                    DemoStudentSessionEventRow.event_code == event.event_code,
                )
            )
            if existing is None:
                row = DemoStudentSessionEventRow(
                    id=event.id,
                    institution_id=event.institution_id,
                    group_session_id=event.group_session_id,
                    participant_id=event.participant_id,
                    student_id=event.student_id,
                    event_code=event.event_code,
                    timestamp_offset_seconds=event.timestamp_offset_seconds,
                    wall_clock_time=event.wall_clock_time,
                    category=event.category,
                    severity=event.severity,
                    confidence=event.confidence,
                    bounding_box=event.bounding_box,
                    description=event.description,
                    evidence_frame_url=event.evidence_frame_url,
                    is_demo=event.is_demo,
                )
                session.add(row)

                # Update participant aggregate totals
                participant = session.get(DemoSessionParticipantRow, event.participant_id)
                if participant is not None:
                    participant.total_events += 1
                    # Strict severity-based aggregation:
                    # ONLY increment critical_events when severity is strictly CRITICAL
                    if event.severity == "CRITICAL":
                        participant.critical_events += 1
                    if event.severity in ("HIGH", "CRITICAL"):
                        participant.individual_monitoring_status = "FLAGGED"
                        deduction = 0.20 if event.severity == "CRITICAL" else 0.10
                        participant.compliance_score = max(0.0, participant.compliance_score - deduction)
                    elif event.severity == "MEDIUM":
                        participant.compliance_score = max(0.0, participant.compliance_score - 0.05)
        return event

    def start_group_session(
        self, group_session_id: UUID, start_time: datetime | None = None
    ) -> DemoGroupSession:
        """Transitions group session to IN_PROGRESS. Idempotent: reconnects never overwrite actual_start."""
        with self.session_scope() as session:
            sess = session.get(DemoGroupSessionRow, group_session_id)
            if sess is None:
                raise ValueError(f"Group session {group_session_id} not found")
            if sess.actual_start is None:
                sess.actual_start = start_time or datetime.now(UTC)
            sess.status = "IN_PROGRESS"
            session.commit()
            return sess.to_pydantic()

    def complete_group_session(
        self, group_session_id: UUID, end_time: datetime | None = None
    ) -> DemoGroupSession:
        """Transitions group session to COMPLETED. Idempotent: repeated calls never overwrite actual_end."""
        with self.session_scope() as session:
            sess = session.get(DemoGroupSessionRow, group_session_id)
            if sess is None:
                raise ValueError(f"Group session {group_session_id} not found")
            if sess.actual_end is None:
                sess.actual_end = end_time or datetime.now(UTC)
            sess.status = "COMPLETED"
            session.commit()
            return sess.to_pydantic()

    def get_group_session(self, group_session_id: UUID) -> DemoGroupSession | None:
        with self.session_scope() as session:
            row = session.get(DemoGroupSessionRow, group_session_id)
            return row.to_pydantic() if row else None

    def get_group_session_by_code(self, session_code: str) -> DemoGroupSession | None:
        with self.session_scope() as session:
            row = session.scalar(
                select(DemoGroupSessionRow).where(DemoGroupSessionRow.session_code == session_code)
            )
            return row.to_pydantic() if row else None

    def get_group_session_participants(self, group_session_id: UUID) -> list[DemoSessionParticipant]:
        with self.session_scope() as session:
            rows = session.scalars(
                select(DemoSessionParticipantRow).where(
                    DemoSessionParticipantRow.group_session_id == group_session_id
                )
            ).all()
            return [r.to_pydantic() for r in rows]

    def get_student_session_events(
        self, group_session_id: UUID, student_id: UUID
    ) -> list[DemoStudentSessionEvent]:
        """Strictly isolates events belonging to a specific student in a group session."""
        with self.session_scope() as session:
            rows = session.scalars(
                select(DemoStudentSessionEventRow)
                .where(
                    DemoStudentSessionEventRow.group_session_id == group_session_id,
                    DemoStudentSessionEventRow.student_id == student_id,
                )
                .order_by(DemoStudentSessionEventRow.timestamp_offset_seconds)
            ).all()
            return [r.to_pydantic() for r in rows]

    def get_group_session_summary(self, group_session_id: UUID) -> dict[str, Any]:
        """Aggregates group-level examination statistics across enrolled participants."""
        with self.session_scope() as session:
            sess = session.get(DemoGroupSessionRow, group_session_id)
            if sess is None:
                raise ValueError(f"Group session {group_session_id} not found")

            participants = session.scalars(
                select(DemoSessionParticipantRow).where(
                    DemoSessionParticipantRow.group_session_id == group_session_id
                )
            ).all()

            all_events = session.scalars(
                select(DemoStudentSessionEventRow).where(
                    DemoStudentSessionEventRow.group_session_id == group_session_id
                )
            ).all()

            total_participants = len(participants)
            present_count = sum(1 for p in participants if p.attendance_status == "PRESENT")
            absent_count = sum(1 for p in participants if p.attendance_status == "ABSENT")
            flagged_count = sum(1 for p in participants if p.individual_monitoring_status == "FLAGGED")
            avg_compliance = (
                sum(p.compliance_score for p in participants) / total_participants
                if total_participants > 0
                else 1.0
            )

            total_group_events = len(all_events) if all_events else sum(p.total_events for p in participants)
            critical_group_events = (
                sum(1 for e in all_events if e.severity == "CRITICAL")
                if all_events
                else sum(p.critical_events for p in participants)
            )
            high_group_events = sum(1 for e in all_events if e.severity == "HIGH")
            medium_group_events = sum(1 for e in all_events if e.severity == "MEDIUM")
            low_group_events = sum(1 for e in all_events if e.severity == "LOW")

            actual_dur_min = None
            if sess.actual_start and sess.actual_end:
                actual_dur_min = round((sess.actual_end - sess.actual_start).total_seconds() / 60.0, 2)

            participant_summaries = []
            for p in participants:
                p_evs = [e for e in all_events if e.student_id == p.student_id]
                p_crit = sum(1 for e in p_evs if e.severity == "CRITICAL") if p_evs else p.critical_events
                p_high = sum(1 for e in p_evs if e.severity == "HIGH")
                p_med = sum(1 for e in p_evs if e.severity == "MEDIUM")
                p_low = sum(1 for e in p_evs if e.severity == "LOW")
                participant_summaries.append({
                    "student_id": p.student_id,
                    "student_name": p.student_name,
                    "student_number": p.student_number,
                    "attendance": p.attendance_status,
                    "monitoring_status": p.individual_monitoring_status,
                    "compliance_score": round(p.compliance_score, 4),
                    "total_events": len(p_evs) if p_evs else p.total_events,
                    "critical_events": p_crit,
                    "high_events": p_high,
                    "medium_events": p_med,
                    "low_events": p_low,
                })

            return {
                "group_session_id": group_session_id,
                "session_code": sess.session_code,
                "title": sess.title,
                "exam_title": sess.exam_title,
                "course_code": sess.course_code,
                "primary_invigilator": sess.primary_invigilator_name,
                "status": sess.status,
                "scheduled_start": sess.scheduled_start.isoformat() if sess.scheduled_start else None,
                "scheduled_end": sess.scheduled_end.isoformat() if sess.scheduled_end else None,
                "scheduled_duration_minutes": sess.duration_minutes,
                "actual_start": sess.actual_start.isoformat() if sess.actual_start else None,
                "actual_end": sess.actual_end.isoformat() if sess.actual_end else None,
                "actual_duration_minutes": actual_dur_min,
                "is_incomplete": bool(sess.actual_start and not sess.actual_end and sess.status != "COMPLETED"),
                "total_enrolled": total_participants,
                "present_count": present_count,
                "absent_count": absent_count,
                "flagged_count": flagged_count,
                "average_compliance_score": round(avg_compliance, 4),
                "total_events": total_group_events,
                "critical_events": critical_group_events,
                "high_events": high_group_events,
                "medium_events": medium_group_events,
                "low_events": low_group_events,
                "participants": participant_summaries,
            }
