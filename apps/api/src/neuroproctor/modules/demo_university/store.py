"""Demo University Store: persistent database-backed repository with query, seed, and reset capabilities."""

from __future__ import annotations

import logging
from typing import Any
from uuid import UUID

from neuroproctor.modules.alerts.contracts import InvigilatorAlert
from neuroproctor.modules.demo_university.generator import (
    INSTITUTION_ID,
    INSTITUTION_NAME,
    DemoDataGenerator,
)
from neuroproctor.modules.demo_university.models import (
    DemoAdministrator,
    DemoAIEvent,
    DemoCourse,
    DemoExam,
    DemoGroupSession,
    DemoInvigilator,
    DemoKnowledgeDoc,
    DemoReport,
    DemoSession,
    DemoStudent,
)
from neuroproctor.modules.demo_university.persistence import DatabaseManager

logger = logging.getLogger("neuroproctor.demo_store")


class DemoUniversityStore:
    """Manages persistent and cached synthetic data for Demo University."""

    _instance: DemoUniversityStore | None = None

    def __init__(self, db_manager: DatabaseManager | None = None) -> None:
        self.db = db_manager or DatabaseManager.get_instance()
        self.institution_id = INSTITUTION_ID
        self.students: list[DemoStudent] = []
        self.invigilators: list[DemoInvigilator] = []
        self.admins: list[DemoAdministrator] = []
        self.courses: list[DemoCourse] = []
        self.exams: list[DemoExam] = []
        self.sessions: list[DemoSession] = []
        self.group_sessions: list[DemoGroupSession] = []
        self.alerts: list[InvigilatorAlert] = []
        self.events: list[DemoAIEvent] = []
        self.reports: list[DemoReport] = []
        self.knowledge_docs: list[DemoKnowledgeDoc] = []
        self.is_seeded: bool = False

        self._initialize()

    @classmethod
    def get_instance(cls, db_manager: DatabaseManager | None = None) -> DemoUniversityStore:
        if cls._instance is None:
            cls._instance = DemoUniversityStore(db_manager)
        return cls._instance

    @classmethod
    def reset_instance(cls) -> None:
        """For testing: clears memory singleton without touching database."""
        cls._instance = None

    def _initialize(self) -> None:
        """Loads data from persistent database if present; otherwise seeds initial data."""
        if self.db.has_demo_data(self.institution_id):
            logger.info("Recovering Demo University dataset from persistent database...")
            self.load_from_db()
            self.is_seeded = True
        else:
            logger.info("No existing demo records found. Performing initial database seed...")
            self.seed(seed=42)

    def load_from_db(self) -> dict[str, int]:
        """Loads all persisted demo records from database into memory."""
        data = self.db.load_all_demo_data(self.institution_id)
        self.students = data["students"]
        self.invigilators = data["invigilators"]
        self.admins = data["admins"]
        self.courses = data["courses"]
        self.exams = data["exams"]
        self.sessions = data["sessions"]
        self.events = data["events"]
        self.reports = data["reports"]
        self.knowledge_docs = data["knowledge_docs"]
        if not self.group_sessions or not self.alerts:
            gen = DemoDataGenerator(seed=42)
            self.group_sessions = gen.generate_group_sessions(self.exams, self.invigilators, self.students)
            self.alerts = gen.generate_alerts(self.sessions, self.events)
        return self.stats()

    def seed(self, seed: int = 42) -> dict[str, int]:
        """Deterministically generates and persists the complete demo environment idempotently."""
        gen = DemoDataGenerator(seed=seed)
        data = gen.generate_all()

        self.students = data["students"]
        self.invigilators = data["invigilators"]
        self.admins = data["admins"]
        self.courses = data["courses"]
        self.exams = data["exams"]
        self.sessions = data["sessions"]
        self.group_sessions = data["group_sessions"]
        self.alerts = data["alerts"]
        self.events = data["events"]
        self.reports = data["reports"]
        self.knowledge_docs = data["knowledge_docs"]

        # Persist to database idempotently
        self.db.save_all_demo_data(
            institution_id=self.institution_id,
            students=self.students,
            invigilators=self.invigilators,
            admins=self.admins,
            courses=self.courses,
            exams=self.exams,
            sessions=self.sessions,
            events=self.events,
            reports=self.reports,
            knowledge_docs=self.knowledge_docs,
        )
        self.is_seeded = True
        return self.stats()

    def reset(self) -> dict[str, int]:
        """Scoped reset: deletes ONLY demo records from database and re-seeds clean initial state."""
        logger.info("Executing scoped demo reset for institution %s...", self.institution_id)
        self.db.reset_demo_data(self.institution_id)
        return self.seed(seed=42)

    def stats(self) -> dict[str, int]:
        return {
            "students": len(self.students),
            "invigilators": len(self.invigilators),
            "admins": len(self.admins),
            "courses": len(self.courses),
            "exams": len(self.exams),
            "sessions": len(self.sessions),
            "group_sessions": len(self.group_sessions),
            "alerts": len(self.alerts),
            "events": len(self.events),
            "reports": len(self.reports),
            "knowledge_docs": len(self.knowledge_docs),
        }

    def verify(self) -> dict[str, Any]:
        """Verifies database integrity, entity relationships, and chronological order."""
        errors: list[str] = []

        expected = {
            "students": 50,
            "invigilators": 10,
            "admins": 5,
            "courses": 15,
            "exams": 12,
            "sessions": 60,
            "events": 552,
            "reports": 35,
            "knowledge_docs": 20,
        }
        actual = self.stats()
        for key, exp_count in expected.items():
            if actual[key] < exp_count:
                errors.append(
                    f"Entity count mismatch for {key}: expected >= {exp_count}, got {actual[key]}"
                )

        student_ids = {s.id for s in self.students}
        exam_ids = {e.id for e in self.exams}
        invigilator_ids = {i.id for i in self.invigilators}
        session_ids = {s.id for s in self.sessions}

        for sess in self.sessions:
            if sess.student_id not in student_ids:
                errors.append(
                    f"Session {sess.session_code} references unknown student_id {sess.student_id}"
                )
            if sess.exam_id not in exam_ids:
                errors.append(
                    f"Session {sess.session_code} references unknown exam_id {sess.exam_id}"
                )
            if sess.invigilator_id not in invigilator_ids:
                errors.append(
                    f"Session {sess.session_code} references unknown invigilator_id {sess.invigilator_id}"
                )

        for ev in self.events:
            if ev.session_id not in session_ids:
                errors.append(f"Event {ev.event_code} references unknown session_id {ev.session_id}")

        for rep in self.reports:
            if rep.session_id not in session_ids:
                errors.append(f"Report {rep.report_code} references unknown session_id {rep.session_id}")

        # Chronological timestamps check within each session
        session_events: dict[UUID, list[DemoAIEvent]] = {}
        for ev in self.events:
            session_events.setdefault(ev.session_id, []).append(ev)

        for sid, evts in session_events.items():
            offsets = [e.timestamp_offset_seconds for e in evts]
            if offsets != sorted(offsets):
                errors.append(f"Session {sid} has events with out-of-order timestamps")

        return {
            "is_valid": len(errors) == 0,
            "entity_counts": actual,
            "errors": errors,
        }

    # Query methods
    def get_session_by_code(self, session_code: str) -> DemoSession | None:
        for s in self.sessions:
            if s.session_code == session_code:
                return s
        return None

    def get_session_by_id(self, session_id: UUID) -> DemoSession | None:
        for s in self.sessions:
            if s.id == session_id:
                return s
        return None

    def get_events_for_session(self, session_id: UUID) -> list[DemoAIEvent]:
        return [e for e in self.events if e.session_id == session_id]

    def get_report_for_session(self, session_id: UUID) -> DemoReport | None:
        for r in self.reports:
            if r.session_id == session_id:
                return r
        return None

    def get_student_by_number(self, student_number: str) -> DemoStudent | None:
        for s in self.students:
            if s.student_number == student_number:
                return s
        return None

    def get_student_by_id(self, student_id: UUID) -> DemoStudent | None:
        for s in self.students:
            if s.id == student_id:
                return s
        return None

    def get_alerts_for_session(self, session_id: UUID) -> list[InvigilatorAlert]:
        return [a for a in self.alerts if a.attempt_id == session_id]

    def get_unresolved_alerts(self, session_id: UUID | None = None) -> list[InvigilatorAlert]:
        if session_id:
            return [a for a in self.alerts if a.attempt_id == session_id and a.status == "UNACKNOWLEDGED"]
        return [a for a in self.alerts if a.status == "UNACKNOWLEDGED"]

    def get_group_sessions(self, invigilator_id: UUID | None = None) -> list[DemoGroupSession]:
        if invigilator_id:
            return [g for g in self.group_sessions if g.primary_invigilator_id == invigilator_id]
        return self.group_sessions

    def get_sessions_for_student(self, student_id_or_number: UUID | str) -> list[DemoSession]:
        res = []
        for s in self.sessions:
            if isinstance(student_id_or_number, UUID) and s.student_id == student_id_or_number:
                res.append(s)
            elif isinstance(student_id_or_number, str) and (s.student_number == student_id_or_number or str(s.student_id) == student_id_or_number):
                res.append(s)
        return res

    def get_sessions_with_suspicious_events(self) -> list[DemoSession]:
        return [s for s in self.sessions if s.critical_events > 0 or s.status == "FLAGGED_FOR_REVIEW"]

    def is_invigilator_authorized_for_session(
        self,
        invigilator_id: UUID | None,
        session_id_or_code: UUID | str,
    ) -> bool:
        """Verifies if an invigilator is assigned to the session with an ACCEPTED assignment."""
        if invigilator_id is None:
            return True  # System/admin scope bypass or unconstrained query handled by caller
        sess = None
        if isinstance(session_id_or_code, str):
            sess = self.get_session_by_code(session_id_or_code)
        if sess is None:
            sess = self.get_session_by_id(UUID(str(session_id_or_code)))
        if sess is None:
            return False

        # Direct individual session assignment
        if sess.invigilator_id == invigilator_id:
            return True

        # Group session assignment matching exam_id
        for g in self.group_sessions:
            if g.exam_id == sess.exam_id and g.primary_invigilator_id == invigilator_id:
                if g.assignment_status == "ACCEPTED":
                    return True

        return False
