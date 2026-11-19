"""AI Tools and Actions for NeuroProctor AI Ecosystem.

Implements read-only decision-support tools for session investigation, student search,
alert history, event summarization, report generation, and system explanations.
Strictly prohibits autonomous system mutations (account creation, examination cancellations,
assignment modifications, alert dismissals, student record edits).
"""

from __future__ import annotations

import logging
from typing import Any
from uuid import UUID

from neuroproctor.common.errors import ApiError
from neuroproctor.modules.demo_university.models import DemoAIEvent, DemoSession, DemoStudent
from neuroproctor.modules.demo_university.store import DemoUniversityStore
from neuroproctor.modules.report_intelligence.generator import ReportIntelligenceGenerator
from neuroproctor.modules.session_intelligence.video_index import format_timecode

logger = logging.getLogger("neuroproctor.ai_tools")

# Strictly forbidden autonomous actions
FORBIDDEN_MUTATION_ACTIONS = frozenset({
    "create_invigilator",
    "delete_invigilator",
    "assign_examination",
    "cancel_examination",
    "change_session_assignment",
    "reassign_session",
    "resolve_alert",
    "dismiss_alert",
    "modify_student_record",
    "delete_student_record",
    "override_grade",
})


class AIToolExecutor:
    """Executes authorized read-only tools and enforces mutation safety barriers."""

    def __init__(
        self,
        store: DemoUniversityStore | None = None,
        report_generator: ReportIntelligenceGenerator | None = None,
    ) -> None:
        self.store = store or DemoUniversityStore.get_instance()
        self.report_gen = report_generator or ReportIntelligenceGenerator()

    async def execute_action(
        self,
        action_name: str,
        params: dict[str, Any],
        user_role: str = "invigilator",
        institution_id: UUID | None = None,
    ) -> dict[str, Any]:
        """Dispatch action to tool or reject forbidden mutations."""
        action_clean = action_name.strip().lower()

        # Strict safety guard: reject prohibited autonomous mutations
        if action_clean in FORBIDDEN_MUTATION_ACTIONS:
            logger.warning("AUDIT ALERT [BLOCKED_MUTATION]: AI attempted prohibited mutation action '%s'", action_name)
            raise ApiError(
                "MUTATION_FORBIDDEN",
                f"Action '{action_name}' is forbidden for AI execution. NeuroProctor restricts "
                f"administrative mutations (account management, exam scheduling, assignment edits, "
                f"and alert dismissals) to authenticated human workflows.",
                403,
            )

        if action_clean == "read_session_details":
            return await self.read_session_details(
                session_identifier=params.get("session_identifier") or params.get("session_code"),
                institution_id=institution_id,
                user_role=user_role,
            )
        elif action_clean == "search_student_records":
            return await self.search_student_records(
                query=params.get("query", ""),
                institution_id=institution_id,
                user_role=user_role,
            )
        elif action_clean == "get_alert_history":
            return await self.get_alert_history(
                session_identifier=params.get("session_identifier") or params.get("session_code"),
                severity=params.get("severity"),
                status=params.get("status"),
                institution_id=institution_id,
            )
        elif action_clean == "summarize_events":
            return await self.summarize_events(
                session_identifier=params.get("session_identifier") or params.get("session_code"),
                category=params.get("category"),
                time_window_start=params.get("time_window_start"),
                time_window_end=params.get("time_window_end"),
            )
        elif action_clean == "generate_report":
            return await self.generate_report(
                report_type=params.get("report_type", "full_invigilator_report"),
                session_identifier=params.get("session_identifier") or params.get("session_code", "SESS-2026-001"),
                institution_id=institution_id,
            )
        elif action_clean == "explain_system_functionality":
            return await self.explain_system_functionality(
                topic=params.get("topic", ""),
                user_role=user_role,
                institution_id=institution_id,
            )
        else:
            raise ApiError("UNKNOWN_TOOL", f"AI Tool '{action_name}' is not recognized.", 400)

    async def read_session_details(
        self,
        session_identifier: str | UUID | None,
        institution_id: UUID | None = None,
        user_role: str = "invigilator",
    ) -> dict[str, Any]:
        """Read authorized session metadata and parameters."""
        if not session_identifier:
            raise ApiError("INVALID_PARAMETERS", "session_identifier is required", 400)

        session = None
        if isinstance(session_identifier, str):
            session = self.store.get_session_by_code(session_identifier)
        if session is None:
            try:
                session = self.store.get_session_by_id(UUID(str(session_identifier)))
            except Exception:
                pass

        if session is None:
            raise ApiError("SESSION_NOT_FOUND", f"Session '{session_identifier}' does not exist.", 404)

        if institution_id is not None and session.institution_id != institution_id:
            raise ApiError("CROSS_TENANT_DENIED", "Cannot access session belonging to another institution.", 403)

        return {
            "session_code": session.session_code,
            "exam_title": session.exam_title,
            "course_code": session.course_code,
            "student_name": session.student_name,
            "student_number": session.student_number,
            "invigilator_name": session.invigilator_name,
            "scheduled_start": session.start_time.isoformat(),
            "scheduled_end": session.end_time.isoformat(),
            "duration_minutes": int(session.duration_seconds // 60),
            "compliance_score": session.compliance_score,
            "human_review_status": session.human_review_status,
            "status": session.status,
            "total_events": session.total_events,
            "critical_events": session.critical_events,
        }

    async def search_student_records(
        self,
        query: str,
        institution_id: UUID | None = None,
        user_role: str = "invigilator",
    ) -> dict[str, Any]:
        """Search authorized student profiles matching name or student number."""
        q = query.strip().lower()
        matched = []
        for s in self.store.students:
            if q in s.full_name.lower() or q in s.student_number.lower() or q in s.email.lower():
                matched.append({
                    "student_id": str(s.id),
                    "student_number": s.student_number,
                    "full_name": s.full_name,
                    "department": s.department,
                    "program": s.program,
                    "year_of_study": s.year_of_study,
                    "biometric_enrolled": s.biometric_enrolled,
                    "compliance_rating": s.compliance_rating,
                })
        return {"query": query, "total_matches": len(matched), "students": matched[:10]}

    async def get_alert_history(
        self,
        session_identifier: str | UUID | None,
        severity: str | None = None,
        status: str | None = None,
        institution_id: UUID | None = None,
    ) -> dict[str, Any]:
        """Retrieve alert history for a session with status and severity filters."""
        if not session_identifier:
            raise ApiError("INVALID_PARAMETERS", "session_identifier is required", 400)

        session = self.store.get_session_by_code(str(session_identifier))
        if session is None:
            try:
                session = self.store.get_session_by_id(UUID(str(session_identifier)))
            except Exception:
                pass

        if session is None:
            raise ApiError("SESSION_NOT_FOUND", f"Session '{session_identifier}' does not exist.", 404)

        if institution_id is not None and session.institution_id != institution_id:
            raise ApiError("CROSS_TENANT_DENIED", "Access to session alert history from another institution is forbidden.", 403)

        alerts = self.store.get_alerts_for_session(session.id)
        if severity:
            alerts = [a for a in alerts if a.severity == severity.upper()]
        if status:
            alerts = [a for a in alerts if a.status == status.upper()]

        return {
            "session_code": session.session_code,
            "total_alerts": len(alerts),
            "alerts": [
                {
                    "id": str(a.id),
                    "title": a.title,
                    "severity": a.severity,
                    "status": a.status,
                    "message": a.message,
                    "created_at": a.created_at.isoformat(),
                    "requires_action": a.requires_action,
                }
                for a in alerts
            ],
        }

    async def summarize_events(
        self,
        session_identifier: str | UUID | None,
        category: str | None = None,
        time_window_start: float | None = None,
        time_window_end: float | None = None,
    ) -> dict[str, Any]:
        """Summarize examination event chronology within an optional time window."""
        if not session_identifier:
            raise ApiError("INVALID_PARAMETERS", "session_identifier is required", 400)

        session = self.store.get_session_by_code(str(session_identifier))
        if session is None:
            try:
                session = self.store.get_session_by_id(UUID(str(session_identifier)))
            except Exception:
                pass

        if session is None:
            raise ApiError("SESSION_NOT_FOUND", f"Session '{session_identifier}' does not exist.", 404)

        events = self.store.get_events_for_session(session.id)
        if category:
            events = [e for e in events if e.category == category]
        if time_window_start is not None:
            events = [e for e in events if e.timestamp_offset_seconds >= time_window_start]
        if time_window_end is not None:
            events = [e for e in events if e.timestamp_offset_seconds <= time_window_end]

        return {
            "session_code": session.session_code,
            "event_count": len(events),
            "events": [
                {
                    "event_code": e.event_code,
                    "category": e.category,
                    "severity": e.severity,
                    "timecode": format_timecode(e.timestamp_offset_seconds),
                    "confidence": e.confidence,
                    "description": e.description,
                }
                for e in events[:20]
            ],
        }

    async def generate_report(
        self,
        report_type: str,
        session_identifier: str | UUID,
        institution_id: UUID | None = None,
    ) -> dict[str, Any]:
        """Generate any of the 6 official examination reports."""
        r_type = report_type.lower()
        if "session_summary" in r_type or "examination_session" in r_type:
            rep = await self.report_gen.generate_examination_session_summary(session_identifier)
            return rep.model_dump(mode="json")
        elif "student" in r_type or "activity" in r_type:
            rep = await self.report_gen.generate_student_activity_summary(session_identifier)
            return rep.model_dump(mode="json")
        elif "suspicious" in r_type or "incident" in r_type:
            rep = await self.report_gen.generate_suspicious_incident_summary(session_identifier)
            return rep.model_dump(mode="json")
        elif "alert" in r_type or "timeline" in r_type:
            rep = await self.report_gen.generate_alert_timeline_summary(session_identifier)
            return rep.model_dump(mode="json")
        elif "institution" in r_type or "admin" in r_type:
            rep = await self.report_gen.generate_institution_admin_summary(institution_id)
            return rep.model_dump(mode="json")
        else:
            rep = await self.report_gen.generate_invigilator_session_report(session_identifier)
            return rep.model_dump(mode="json")

    async def explain_system_functionality(
        self,
        topic: str,
        user_role: str = "admin",
        institution_id: UUID | None = None,
    ) -> dict[str, Any]:
        """Explain system architecture, active computer vision models, or platform policies."""
        from neuroproctor.modules.rag.hybrid_retriever import HybridRAGRetriever
        retriever = HybridRAGRetriever()
        inst_id = institution_id or self.store.institution_id
        if retriever.bm25_index.doc_count == 0:
            await retriever.ingest_knowledge_docs(self.store.knowledge_docs, inst_id)
        res = await retriever.retrieve(query=topic, institution_id=inst_id, top_k=3, user_role=user_role)
        return {
            "topic": topic,
            "explanation": res.combined_context,
            "citations": [c.model_dump(mode="json") for c in res.citations],
        }

    def get_tool_catalog(self, user_role: str = "invigilator") -> list[dict[str, Any]]:
        """Return schema descriptors for authorized read-only AI tools."""
        return [
            {
                "name": "read_session_details",
                "description": "Read authorized session metadata, scheduled times, student info, and compliance score.",
                "parameters": {"session_identifier": "string (session_code or UUID)"},
                "read_only": True,
            },
            {
                "name": "search_student_records",
                "description": "Search authorized student profiles by name or student number.",
                "parameters": {"query": "string"},
                "read_only": True,
            },
            {
                "name": "get_alert_history",
                "description": "Retrieve chronological alerts for an examination session with optional severity filtering.",
                "parameters": {"session_identifier": "string", "severity": "optional string (HIGH, CRITICAL)", "status": "optional string"},
                "read_only": True,
            },
            {
                "name": "summarize_events",
                "description": "Summarize proctoring events and milestones within an optional time offset window.",
                "parameters": {"session_identifier": "string", "time_window_start": "optional float", "time_window_end": "optional float"},
                "read_only": True,
            },
            {
                "name": "generate_report",
                "description": "Generate an evidence-grounded decision-support report (session_summary, student_activity, suspicious_incidents, alert_timeline, full_invigilator_report, institution_summary).",
                "parameters": {"report_type": "string", "session_identifier": "string"},
                "read_only": True,
            },
            {
                "name": "explain_system_functionality",
                "description": "Retrieve authoritative technical explanations regarding CV models, LMS sync, and academic integrity policies.",
                "parameters": {"topic": "string"},
                "read_only": True,
            },
        ]
