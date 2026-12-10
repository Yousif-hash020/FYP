"""Evidence-Grounded AI Session Intelligence Service.

Provides complete read-only natural-language query capabilities for both:
- Individual Session Retrieval (roster, 4-state attendance, alerts, timing, compliance, overview)
- Aggregate Session Retrieval (authenticated user/institutional counts, history, upcoming, comparisons)

Enforces strict tenant, role, and invigilator assignment scoping, safe null handling,
zero fabricated counts, and clean human-readable formatting.
"""

from __future__ import annotations

import logging
import re
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from typing import Any
from uuid import UUID

from sqlalchemy import String, and_, func, or_, select

from neuroproctor.common.rbac import ADMIN_ROLES, resolve_invigilator_identity_ids
from neuroproctor.modules.alerts.models import InvigilatorAlertRow
from neuroproctor.modules.demo_university.models import (
    DemoAdministratorRow,
    DemoGroupSessionAssignmentHistoryRow,
    DemoGroupSessionRow,
    DemoSessionParticipantRow,
    DemoStudentRow,
    ExamSessionAttendanceRow,
    SessionLifecycleEventRow,
)
from neuroproctor.modules.demo_university.persistence import DatabaseManager
from neuroproctor.modules.rag.query_optimizer import QueryOptimizer
from neuroproctor.modules.session_intelligence.contracts import (
    EventCitation,
    SessionQAResponse,
)

logger = logging.getLogger("neuroproctor.session_qa_service")


@dataclass
class AttendanceBreakdown:
    """Four-way classified attendance view joined across roster and biometric records."""

    total_registered: int = 0
    present_verified: list[dict[str, Any]] = field(default_factory=list)
    present_unverified: list[dict[str, Any]] = field(default_factory=list)
    confirmed_absent: list[dict[str, Any]] = field(default_factory=list)
    unknown_unverified: list[dict[str, Any]] = field(default_factory=list)
    failed_verification: list[dict[str, Any]] = field(default_factory=list)
    has_attendance_rows: bool = False


class ExamSessionIntelligenceService:
    """Read-only AI service answering individual and aggregate queries on group sessions."""

    def __init__(self, db_manager: DatabaseManager | None = None) -> None:
        self.db = db_manager or DatabaseManager.get_instance()

    def _format_dt(self, dt: datetime | None, tz_name: str = "UTC") -> str:
        if not dt:
            return "Not recorded"
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.strftime("%Y-%m-%d %H:%M") + f" {tz_name}"

    @staticmethod
    def _format_confidence(val: float | None) -> str:
        if val is None:
            return "N/A"
        return f"{float(val):.2f}"

    @staticmethod
    def _format_duration(start_dt: datetime | None, end_dt: datetime | None) -> str | None:
        if not start_dt or not end_dt:
            return None
        s_utc = start_dt if start_dt.tzinfo else start_dt.replace(tzinfo=timezone.utc)
        e_utc = end_dt if end_dt.tzinfo else end_dt.replace(tzinfo=timezone.utc)
        total_seconds = max(0, int((e_utc - s_utc).total_seconds()))
        hours, remainder = divmod(total_seconds, 3600)
        minutes, seconds = divmod(remainder, 60)
        if hours > 0:
            return f"{hours} hour(s), {minutes} minute(s)"
        if minutes > 0:
            return f"{minutes} minute(s) {seconds} second(s)"
        return f"{seconds} second(s)"

    def _build_session_attendance_breakdown(
        self,
        session: Any,
        target_sess: DemoGroupSessionRow,
    ) -> AttendanceBreakdown:
        """Join DemoSessionParticipantRow, ExamSessionAttendanceRow, and DemoStudentRow cleanly."""
        parts = session.scalars(
            select(DemoSessionParticipantRow).where(
                DemoSessionParticipantRow.group_session_id == target_sess.id
            )
        ).all()
        att_rows = session.scalars(
            select(ExamSessionAttendanceRow).where(
                ExamSessionAttendanceRow.session_id == target_sess.id
            )
        ).all()

        part_by_student = {p.student_id: p for p in parts}
        att_by_student = {a.student_id: a for a in att_rows}
        all_student_ids = list(dict.fromkeys([*part_by_student.keys(), *att_by_student.keys()]))

        student_rows = (
            session.scalars(select(DemoStudentRow).where(DemoStudentRow.id.in_(all_student_ids))).all()
            if all_student_ids
            else []
        )
        stu_by_id = {st.id: st for st in student_rows}

        breakdown = AttendanceBreakdown(
            total_registered=len(all_student_ids),
            has_attendance_rows=bool(att_rows),
        )

        tz = target_sess.timezone or "UTC"
        for sid in all_student_ids:
            part = part_by_student.get(sid)
            att = att_by_student.get(sid)
            stu = stu_by_id.get(sid)

            name = (
                (part.student_name if part else None)
                or (stu.full_name if stu else None)
                or (att.canonical_roll_number if att else "Unknown Student")
            )
            roll = (
                (att.canonical_roll_number if att else None)
                or (part.student_number if part else None)
                or (stu.student_number if stu else "N/A")
            )
            status = (
                (att.attendance_status if att else None)
                or (part.attendance_status if part else None)
                or "NOT_STARTED"
            ).upper()
            method = att.verification_method if att else None
            conf = att.verification_confidence if att else None
            join_dt = (att.first_verified_at if att else None) or (part.join_time if part else None)
            reason = att.manual_review_reason if att else None

            entry = {
                "student_id": str(sid),
                "name": name,
                "roll_number": roll,
                "status": status,
                "method": method or "Not recorded",
                "confidence": self._format_confidence(conf),
                "first_seen": self._format_dt(join_dt, tz) if join_dt else "Not recorded",
                "reason": reason,
            }

            if status in ("PRESENT", "ATTENDED"):
                breakdown.present_verified.append(entry)
            elif status == "ABSENT":
                breakdown.confirmed_absent.append(entry)
            elif status == "REVIEW_REQUIRED" and (
                join_dt is not None
                or method in ("IDENTITY_CONFLICT_DETECTED", "UNVERIFIED_PRESENCE")
                or (part is not None and part.individual_monitoring_status == "VERIFIED")
            ):
                breakdown.present_unverified.append(entry)
                if method == "IDENTITY_CONFLICT_DETECTED" or conf is not None:
                    breakdown.failed_verification.append(entry)
            elif status == "REVIEW_REQUIRED":
                breakdown.unknown_unverified.append(entry)
                if method == "IDENTITY_CONFLICT_DETECTED":
                    breakdown.failed_verification.append(entry)
            else:
                # NOT_STARTED, PENDING_VERIFICATION, NOT_APPLICABLE, SCHEDULED
                breakdown.unknown_unverified.append(entry)

        for bucket in (
            breakdown.present_verified,
            breakdown.present_unverified,
            breakdown.confirmed_absent,
            breakdown.unknown_unverified,
            breakdown.failed_verification,
        ):
            bucket.sort(key=lambda item: item["roll_number"])

        return breakdown

    def _build_alert_citations(
        self,
        target_sess: DemoGroupSessionRow,
        alert_rows: list[InvigilatorAlertRow],
    ) -> list[EventCitation]:
        citations: list[EventCitation] = []
        for al in alert_rows[:8]:
            offset = 0.0
            if target_sess.actual_start and al.last_occurred_at:
                s_dt = target_sess.actual_start if target_sess.actual_start.tzinfo else target_sess.actual_start.replace(tzinfo=timezone.utc)
                a_dt = al.last_occurred_at if al.last_occurred_at.tzinfo else al.last_occurred_at.replace(tzinfo=timezone.utc)
                offset = max(0.0, (a_dt - s_dt).total_seconds())
            mins, secs = divmod(int(offset), 60)
            citations.append(
                EventCitation(
                    event_code=str(al.id)[:8],
                    category=al.alert_type,
                    severity=al.severity,
                    timestamp_offset_seconds=offset,
                    wall_clock_time=al.last_occurred_at if (al.last_occurred_at and al.last_occurred_at.tzinfo) else (
                        al.last_occurred_at.replace(tzinfo=timezone.utc) if al.last_occurred_at else datetime.now(timezone.utc)
                    ),
                    timecode=f"{mins:02d}:{secs:02d}",
                    confidence=float(al.confidence if al.confidence is not None else 0.0),
                    description=al.message or al.title or "Recorded alert",
                    evidence_frame_url=None,
                    video_segment_index=int(offset // 30),
                )
            )
        return citations

    def _format_attendance_response(
        self,
        target_sess: DemoGroupSessionRow,
        att: AttendanceBreakdown,
        q_raw: str,
        q_lower: str,
    ) -> SessionQAResponse:
        """Build a clean, authoritative attendance answer distinguishing all 4 states."""
        sess_status = target_sess.status.upper()
        lines = [
            f"Attendance Report - {target_sess.session_code} ({target_sess.title})",
            f"Status: {sess_status}",
            f"- Registered candidates: {att.total_registered}",
            f"- Present and face-verified: {len(att.present_verified)}",
            f"- Present (face verification needs review): {len(att.present_unverified)}",
            f"- Confirmed absent: {len(att.confirmed_absent)}",
            f"- Unverified or pending: {len(att.unknown_unverified)}",
        ]

        if sess_status in ("CANCELLED", "CANCELED"):
            lines.append("")
            lines.append("Note: This examination session was canceled, so candidate attendance is not applicable.")
        elif sess_status == "SCHEDULED":
            lines.append("")
            lines.append("Note: This examination has not started yet; live attendance verification has not begun.")
        elif (
            att.total_registered == 0
            or not att.has_attendance_rows
            or (not att.present_verified and not att.present_unverified and not att.confirmed_absent)
        ):
            lines.append("")
            lines.append("Note: No attendance data has been recorded for this session yet.")

        is_absent_focus = any(k in q_lower for k in ("absent", "missed", "did not attend", "missing"))
        is_failed_focus = any(k in q_lower for k in ("failed face", "mismatch", "not verified", "unverified", "conflict"))
        is_present_focus = any(k in q_lower for k in ("present", "attended"))

        def _fmt_list(title: str, rows: list[dict[str, Any]], include_reason: bool = False) -> None:
            lines.append("")
            lines.append(f"{title}:")
            if not rows:
                lines.append("- None")
                return
            for r in rows:
                detail = f"Method: {r['method']}, Confidence: {r['confidence']}"
                if r["first_seen"] != "Not recorded":
                    detail += f", First seen: {r['first_seen']}"
                if include_reason and r.get("reason"):
                    detail += f", Note: {r['reason']}"
                lines.append(f"- {r['name']} ({r['roll_number']}) - {r['status']} ({detail})")

        if is_failed_focus:
            _fmt_list("Students Failing or Needing Face Verification", att.failed_verification or att.present_unverified, include_reason=True)
            if att.unknown_unverified:
                _fmt_list("Unverified / Pending Students", att.unknown_unverified, include_reason=True)
            if att.confirmed_absent:
                _fmt_list("Absent (Not Verified by Face Recognition)", att.confirmed_absent)
        elif is_absent_focus:
            _fmt_list("Confirmed Absent Students", att.confirmed_absent)
            if att.present_unverified:
                _fmt_list("Present (Unverified / Needs Review - Not Absent)", att.present_unverified, include_reason=True)
            if att.present_verified:
                _fmt_list("Present and Face-Verified Students", att.present_verified)
        elif is_present_focus:
            _fmt_list("Present and Face-Verified Students", att.present_verified)
            if att.present_unverified:
                _fmt_list("Present (Face Verification Needs Review)", att.present_unverified, include_reason=True)
            if att.confirmed_absent:
                _fmt_list("Confirmed Absent Students", att.confirmed_absent)
        else:
            _fmt_list("Present and Face-Verified Students", att.present_verified)
            if att.present_unverified:
                _fmt_list("Present (Face Verification Needs Review)", att.present_unverified, include_reason=True)
            _fmt_list("Confirmed Absent Students", att.confirmed_absent)
            if att.unknown_unverified:
                _fmt_list("Unknown / Unverified Students", att.unknown_unverified, include_reason=True)

        return SessionQAResponse(
            session_code=target_sess.session_code,
            student_name=f"{len(att.present_verified)}/{att.total_registered} Verified Present",
            exam_title=target_sess.title,
            question=q_raw,
            answer="\n".join(lines),
            citations=[],
            video_timecodes=[],
            compliance_score=1.0,
            human_review_status="ATTENDANCE_VERIFIED",
            is_grounded=True,
            model_used="database_session_intelligence",
            relevance_score=0.95,
            has_relevant_evidence=True,
            retrieval_mode="INDIVIDUAL_SESSION",
        )

    def _answer_target_session_query(
        self,
        session: Any,
        target_sess: DemoGroupSessionRow,
        q_raw: str,
        q_lower: str,
    ) -> SessionQAResponse:
        """Ground queries targeting an exact authorized examination session using persisted DB state."""
        tz = target_sess.timezone or "UTC"
        sched_start_str = self._format_dt(target_sess.scheduled_start, tz)
        sched_end_str = self._format_dt(target_sess.scheduled_end, tz)
        invig = target_sess.primary_invigilator_name or "Unassigned"
        room = target_sess.room_location or "Main Examination Hall"

        actual_start_str = (
            self._format_dt(target_sess.actual_start, tz)
            if target_sess.actual_start
            else "Not started yet"
        )

        actual_end_dt = target_sess.actual_end
        if actual_end_dt is None and target_sess.status.upper() == "COMPLETED":
            completed_evt = session.scalars(
                select(SessionLifecycleEventRow)
                .where(
                    and_(
                        SessionLifecycleEventRow.group_session_id == target_sess.id,
                        SessionLifecycleEventRow.event_type == "SESSION_COMPLETED",
                    )
                )
                .order_by(SessionLifecycleEventRow.created_at.desc())
            ).first()
            if completed_evt:
                actual_end_dt = completed_evt.created_at

        if actual_end_dt:
            actual_end_str = self._format_dt(actual_end_dt, tz)
        elif target_sess.status.upper() == "COMPLETED":
            actual_end_str = "Completed (end timestamp not recorded)"
        elif target_sess.status.upper() in ("CANCELLED", "CANCELED"):
            actual_end_str = "Not applicable (session canceled)"
        else:
            actual_end_str = "In progress / Not concluded yet"

        actual_duration_str = self._format_duration(target_sess.actual_start, actual_end_dt)

        # Alerts strictly scoped to this group session (or matching exam only if alert has no other group_session_id)
        alert_rows = session.scalars(
            select(InvigilatorAlertRow)
            .where(
                or_(
                    InvigilatorAlertRow.group_session_id == target_sess.id,
                    and_(
                        InvigilatorAlertRow.group_session_id.is_(None),
                        InvigilatorAlertRow.exam_id == target_sess.exam_id,
                    ),
                )
            )
            .order_by(InvigilatorAlertRow.last_occurred_at.asc())
        ).all()

        critical_alerts = [a for a in alert_rows if (a.severity or "").upper() == "CRITICAL"]
        high_alerts = [a for a in alert_rows if (a.severity or "").upper() == "HIGH"]
        med_low_alerts = [a for a in alert_rows if (a.severity or "").upper() in ("MEDIUM", "LOW")]
        resolved_alerts = [a for a in alert_rows if (a.status or "").upper() == "RESOLVED" or a.resolved_at is not None]
        dismissed_alerts = [a for a in alert_rows if (a.status or "").upper() == "DISMISSED"]
        acknowledged_alerts = [a for a in alert_rows if (a.status or "").upper() == "ACKNOWLEDGED"]
        new_alerts = [a for a in alert_rows if (a.status or "").upper() == "NEW"]
        phone_alerts = [a for a in alert_rows if a.alert_type == "PHONE_DETECTED"]
        mismatch_alerts = [a for a in alert_rows if a.alert_type == "IDENTITY_MISMATCH"]

        citations = self._build_alert_citations(target_sess, alert_rows)
        att = self._build_session_attendance_breakdown(session, target_sess)

        is_attendance_q = any(
            k in q_lower
            for k in (
                "attend", "attendance", "present", "absent", "missed", "did not attend",
                "roster", "registered", "failed face", "not verified", "unverified",
            )
        )
        is_critical_q = any(k in q_lower for k in ("critical alert", "critical alerts", "explain any critical", "explain critical"))
        is_alert_count_q = any(k in q_lower for k in ("how many alerts", "count of alerts", "total alerts", "number of alerts"))
        is_alert_resolved_q = any(k in q_lower for k in ("alerts resolved", "alert resolved", "resolved alerts"))
        is_timing_q = any(k in q_lower for k in ("actual start", "actual end", "start time", "end time", "timing", "when did it start", "when did it end"))
        is_compliance_q = any(k in q_lower for k in ("compliance", "compliant", "audit"))
        is_phone_q = any(k in q_lower for k in ("mobile phone", "mobile phones", "phone detection", "phone detections", "phone", "phones", "unauthorized device"))
        is_alert_q = is_critical_q or is_alert_count_q or is_alert_resolved_q or is_phone_q or any(
            k in q_lower for k in ("alert", "alerts", "incident", "incidents", "anomal", "warning", "warnings", "flag", "suspicious", "violation")
        )
        is_cancellation_q = any(k in q_lower for k in ("cancel", "cancelled", "canceled", "cancellation"))
        is_invig_q = any(k in q_lower for k in ("invigilator", "duty", "proctor", "assigned"))

        if is_attendance_q:
            return self._format_attendance_response(target_sess, att, q_raw, q_lower)

        if is_critical_q or is_alert_count_q or is_alert_resolved_q or is_alert_q:
            lines = [
                f"Incident and Alert Summary - {target_sess.session_code} ({target_sess.title})",
                f"Status: {target_sess.status}",
                f"- Total alerts: {len(alert_rows)} (Critical: {len(critical_alerts)}, High: {len(high_alerts)}, Medium/Low: {len(med_low_alerts)})",
                f"- Phone detections: {len(phone_alerts)}",
                f"- Identity mismatches: {len(mismatch_alerts)}",
                f"- Review breakdown: New: {len(new_alerts)}, Acknowledged: {len(acknowledged_alerts)}, Resolved: {len(resolved_alerts)}, Dismissed: {len(dismissed_alerts)}",
            ]
            if not alert_rows:
                lines.append("")
                lines.append(f"No proctoring alerts or security incidents were recorded for session {target_sess.session_code}.")
            else:
                focus_rows = phone_alerts if (is_phone_q and not any(k in q_lower for k in ("all", "incident", "alert", "mismatch"))) else alert_rows
                lines.append("")
                lines.append("Recorded Incidents:")
                for al in focus_rows[:12]:
                    ts_str = self._format_dt(al.last_occurred_at, tz)
                    conf_str = self._format_confidence(al.confidence)
                    lines.append(
                        f"- [{al.alert_type}] {al.severity} at {ts_str} (Confidence: {conf_str}, Status: {al.status}): {al.message or al.title}"
                    )
                if len(focus_rows) > 12:
                    lines.append(f"- Plus {len(focus_rows) - 12} additional recorded alert(s).")

            return SessionQAResponse(
                session_code=target_sess.session_code,
                student_name=f"{len(alert_rows)} Recorded Alerts",
                exam_title=target_sess.title,
                question=q_raw,
                answer="\n".join(lines),
                citations=citations,
                video_timecodes=[],
                compliance_score=0.0 if critical_alerts else (0.7 if alert_rows else 1.0),
                human_review_status="RESOLVED" if alert_rows and not (new_alerts or acknowledged_alerts) else (
                    "PENDING_REVIEW" if alert_rows else target_sess.status
                ),
                is_grounded=True,
                model_used="database_session_intelligence",
                relevance_score=0.94,
                has_relevant_evidence=True,
                retrieval_mode="INDIVIDUAL_SESSION",
            )

        if is_compliance_q:
            lines = [
                f"Session Compliance Assessment - {target_sess.session_code} ({target_sess.title})",
                f"Course: {target_sess.course_code or 'N/A'}",
                f"Status: {target_sess.status}",
                f"Scheduled window: {sched_start_str} to {sched_end_str}",
                f"Actual window: {actual_start_str} to {actual_end_str}",
                "",
                "Attendance:",
                f"- Registered: {att.total_registered}",
                f"- Present and verified: {len(att.present_verified)}",
                f"- Present (needs review): {len(att.present_unverified)}",
                f"- Confirmed absent: {len(att.confirmed_absent)}",
                "",
                "Incident Summary:",
                f"- Total alerts: {len(alert_rows)} (Critical: {len(critical_alerts)}, High: {len(high_alerts)})",
                f"- Phone detections: {len(phone_alerts)}",
                f"- Identity mismatches: {len(mismatch_alerts)}",
                f"- Unresolved alerts: {len(new_alerts) + len(acknowledged_alerts)}",
            ]
            return SessionQAResponse(
                session_code=target_sess.session_code,
                student_name=f"{len(att.present_verified)}/{att.total_registered} Candidates",
                exam_title=target_sess.title,
                question=q_raw,
                answer="\n".join(lines),
                citations=citations,
                video_timecodes=[],
                compliance_score=1.0 if not alert_rows else 0.75,
                human_review_status="PENDING_REVIEW" if (new_alerts or acknowledged_alerts) else target_sess.status,
                is_grounded=True,
                model_used="database_session_intelligence",
                relevance_score=0.92,
                has_relevant_evidence=True,
                retrieval_mode="INDIVIDUAL_SESSION",
            )

        if is_timing_q:
            lines = [
                f"Session Schedule and Timing - {target_sess.session_code} ({target_sess.title})",
                f"Status: {target_sess.status}",
                f"- Scheduled start: {sched_start_str}",
                f"- Scheduled end: {sched_end_str}",
                f"- Actual start: {actual_start_str}",
                f"- Actual end: {actual_end_str}",
            ]
            if actual_duration_str:
                lines.append(f"- Actual duration: {actual_duration_str}")
            return SessionQAResponse(
                session_code=target_sess.session_code,
                student_name=target_sess.status,
                exam_title=target_sess.title,
                question=q_raw,
                answer="\n".join(lines),
                citations=[],
                video_timecodes=[],
                compliance_score=1.0,
                human_review_status=target_sess.status,
                is_grounded=True,
                model_used="database_session_intelligence",
                relevance_score=0.92,
                has_relevant_evidence=True,
                retrieval_mode="INDIVIDUAL_SESSION",
            )

        if is_cancellation_q:
            if target_sess.status.upper() not in ("CANCELLED", "CANCELED"):
                ans = f"Session {target_sess.session_code} ({target_sess.title}) was not canceled. Current status: {target_sess.status}."
            else:
                admin_name = "University Administration"
                if target_sess.canceled_by:
                    admin_row = session.get(DemoAdministratorRow, target_sess.canceled_by)
                    if admin_row:
                        admin_name = f"{admin_row.full_name} ({admin_row.email})"
                cancel_dt_str = self._format_dt(target_sess.canceled_at, tz)
                ans = "\n".join([
                    f"Cancellation Details - {target_sess.session_code} ({target_sess.title})",
                    "Status: CANCELLED",
                    f"- Canceled at: {cancel_dt_str}",
                    f"- Canceled by: {admin_name}",
                    f"- Reason: {target_sess.cancellation_reason or 'Not recorded'}",
                    f"- Originally scheduled: {sched_start_str} to {sched_end_str} (Room: {room})",
                ])
            return SessionQAResponse(
                session_code=target_sess.session_code,
                student_name=target_sess.status,
                exam_title=target_sess.title,
                question=q_raw,
                answer=ans,
                citations=[],
                video_timecodes=[],
                compliance_score=1.0,
                human_review_status="CANCELLED" if target_sess.status.upper() in ("CANCELLED", "CANCELED") else target_sess.status,
                is_grounded=True,
                model_used="database_session_intelligence",
                relevance_score=0.92,
                has_relevant_evidence=True,
                retrieval_mode="INDIVIDUAL_SESSION",
            )

        if is_invig_q:
            lines = [
                f"Invigilator Assignment - {target_sess.session_code} ({target_sess.title})",
                f"- Assigned invigilator: {invig}",
                f"- Assignment status: {target_sess.assignment_status}",
                f"- Session status: {target_sess.status}",
                f"- Scheduled window: {sched_start_str} to {sched_end_str}",
                f"- Room: {room}",
            ]
            if target_sess.decline_reason:
                lines.append(f"- Decline reason: {target_sess.decline_reason}")
            return SessionQAResponse(
                session_code=target_sess.session_code,
                student_name=invig,
                exam_title=target_sess.title,
                question=q_raw,
                answer="\n".join(lines),
                citations=[],
                video_timecodes=[],
                compliance_score=1.0,
                human_review_status=target_sess.assignment_status,
                is_grounded=True,
                model_used="database_session_intelligence",
                relevance_score=0.90,
                has_relevant_evidence=True,
                retrieval_mode="INDIVIDUAL_SESSION",
            )

        # Clean Section-10 Session Overview default
        lines = [
            "Session Overview",
            "",
            f"Session: {target_sess.session_code}",
            f"Course: {target_sess.course_code or 'N/A'} - {target_sess.title}",
            f"Status: {target_sess.status}",
            f"Invigilator: {invig} ({target_sess.assignment_status})",
            f"Scheduled Window: {sched_start_str} to {sched_end_str}",
            f"Actual Window: {actual_start_str} to {actual_end_str}",
            f"Room: {room}",
            "",
            "Attendance:",
            f"- Registered: {att.total_registered}",
            f"- Present and verified: {len(att.present_verified)}",
            f"- Present (needs review): {len(att.present_unverified)}",
            f"- Confirmed absent: {len(att.confirmed_absent)}",
            f"- Unverified or pending: {len(att.unknown_unverified)}",
            "",
            "Incident Summary:",
            f"- Total alerts: {len(alert_rows)} (Critical: {len(critical_alerts)}, High: {len(high_alerts)})",
            f"- Phone detections: {len(phone_alerts)}",
            f"- Identity mismatches: {len(mismatch_alerts)}",
        ]
        return SessionQAResponse(
            session_code=target_sess.session_code,
            student_name=f"{att.total_registered} Registered Candidates",
            exam_title=target_sess.title,
            question=q_raw,
            answer="\n".join(lines),
            citations=citations,
            video_timecodes=[],
            compliance_score=1.0 if not alert_rows else 0.75,
            human_review_status=target_sess.status,
            is_grounded=True,
            model_used="database_session_intelligence",
            relevance_score=0.92,
            has_relevant_evidence=True,
            retrieval_mode="INDIVIDUAL_SESSION",
        )

    @staticmethod
    def _effective_session_dt(s: DemoGroupSessionRow) -> datetime:
        dt = s.actual_start or s.scheduled_start or s.created_at
        if dt.tzinfo is None:
            return dt.replace(tzinfo=timezone.utc)
        return dt

    def _answer_aggregate_sessions_query(
        self,
        scoped_sessions: list[DemoGroupSessionRow],
        q_raw: str,
        q_lower: str,
        user_role: str,
    ) -> SessionQAResponse:
        """Execute structured aggregate analytics over strictly authorized sessions."""
        now_utc = datetime.now(timezone.utc)
        filtered = list(scoped_sessions)
        scope_note = ""

        # Timeframe filter ("this month", "current semester", "upcoming")
        if any(p in q_lower for p in ("this month", "current month")):
            filtered = [
                s for s in filtered
                if self._effective_session_dt(s).year == now_utc.year
                and self._effective_session_dt(s).month == now_utc.month
            ]
            scope_note = f"Timeframe: Current Month ({now_utc.strftime('%B %Y')})"
        elif any(p in q_lower for p in ("this semester", "current semester")):
            m = now_utc.month
            if m <= 5:
                sem_label, months = f"Spring {now_utc.year} (Jan-May)", {1, 2, 3, 4, 5}
            elif m <= 7:
                sem_label, months = f"Summer {now_utc.year} (Jun-Jul)", {6, 7}
            else:
                sem_label, months = f"Fall {now_utc.year} (Aug-Dec)", {8, 9, 10, 11, 12}
            filtered = [
                s for s in filtered
                if self._effective_session_dt(s).year == now_utc.year
                and self._effective_session_dt(s).month in months
            ]
            scope_note = f"Timeframe: Current Semester ({sem_label})"

        completed = [s for s in filtered if s.status.upper() == "COMPLETED"]
        scheduled = [s for s in filtered if s.status.upper() == "SCHEDULED"]
        live = [s for s in filtered if s.status.upper() in ("LIVE", "IN_PROGRESS")]
        canceled = [s for s in filtered if s.status.upper() in ("CANCELLED", "CANCELED")]

        total = len(filtered)
        upcoming = [
            s for s in scheduled
            if (s.scheduled_start.replace(tzinfo=timezone.utc) if s.scheduled_start.tzinfo is None else s.scheduled_start) >= now_utc - timedelta(minutes=15)
        ] or scheduled

        is_compare = "compare" in q_lower
        is_list_completed = any(p in q_lower for p in ("list", "show")) and "completed" in q_lower
        is_list_upcoming = any(p in q_lower for p in ("upcoming", "scheduled sessions", "my scheduled"))
        is_list_canceled = ("list" in q_lower or "show" in q_lower) and ("canceled" in q_lower or "cancelled" in q_lower)
        is_history = any(p in q_lower for p in ("history", "this month", "current semester"))

        role_label = "My Session Statistics" if user_role.lower() == "invigilator" else "Authorized Institutional Session Statistics"
        lines: list[str] = [role_label]
        if scope_note:
            lines.append(scope_note)
        lines.extend([
            "",
            f"- Completed: {len(completed)}",
            f"- Scheduled: {len(scheduled)}",
            f"- Live: {len(live)}",
            f"- Canceled: {len(canceled)}",
            "",
            f"Total Sessions: {total}",
        ])

        if "assigned to me" in q_lower or "assigned" in q_lower:
            acc = sum(1 for s in filtered if s.assignment_status == "ACCEPTED")
            pend = sum(1 for s in filtered if s.assignment_status == "PENDING")
            dec = sum(1 for s in filtered if s.assignment_status == "DECLINED")
            lines.append("")
            lines.append(f"Assignment Breakdown: Accepted: {acc}, Pending: {pend}, Declined: {dec}")

        if is_compare:
            comp_pct = round((len(completed) / total) * 100.0, 1) if total else 0.0
            canc_pct = round((len(canceled) / total) * 100.0, 1) if total else 0.0
            lines.append("")
            lines.append(f"Comparison: Completed ({len(completed)}, {comp_pct}%) vs Canceled ({len(canceled)}, {canc_pct}%) out of {total} authorized session(s).")

        def _append_session_list(heading: str, items: list[DemoGroupSessionRow]) -> None:
            lines.append("")
            lines.append(f"{heading}:")
            if not items:
                lines.append("- None recorded")
                return
            for s in items[:15]:
                dt_str = self._format_dt(s.actual_end or s.actual_start or s.scheduled_start, s.timezone or "UTC")
                lines.append(f"- {s.session_code} | {s.title} | Status: {s.status} ({s.assignment_status}) | {dt_str}")

        if is_list_completed:
            _append_session_list("Completed Sessions", completed)
        elif is_list_upcoming:
            _append_session_list("Upcoming / Scheduled Sessions", upcoming)
        elif is_list_canceled:
            _append_session_list("Canceled Sessions", canceled)
        elif is_history or total <= 10:
            _append_session_list("Authorized Sessions", filtered)

        return SessionQAResponse(
            session_code="AGGREGATE",
            student_name=f"{total} Authorized Sessions",
            exam_title="Session History & Analytics",
            question=q_raw,
            answer="\n".join(lines),
            citations=[],
            video_timecodes=[],
            compliance_score=1.0,
            human_review_status="AGGREGATE_ANALYTICS",
            is_grounded=True,
            model_used="database_session_intelligence",
            relevance_score=0.96,
            has_relevant_evidence=True,
            retrieval_mode="AGGREGATE_SESSIONS",
        )

    def answer_query(
        self,
        question: str,
        institution_id: UUID,
        user_role: str = "university_admin",
        session_identifier: str | UUID | None = None,
        user_id: UUID | str | None = None,
        user_email: str | None = None,
        invigilator_ids: list[UUID] | None = None,
    ) -> SessionQAResponse:
        """Process individual or aggregate queries over authorized institutional sessions."""
        q_raw = question.strip()
        q_lower = q_raw.lower()
        role_lower = (user_role or "invigilator").lower()

        if role_lower == "student":
            return SessionQAResponse(
                session_code="RESTRICTED",
                student_name="Restricted",
                exam_title="Restricted",
                question=q_raw,
                answer="Access Denied: Students cannot inspect institutional examination sessions or peer attendance records.",
                citations=[],
                video_timecodes=[],
                compliance_score=0.0,
                human_review_status="ACCESS_DENIED",
                is_grounded=True,
                model_used="rbac_guard",
                relevance_score=0.0,
                has_relevant_evidence=False,
            )

        with self.db.session_scope() as session:
            all_inst_sessions = session.scalars(
                select(DemoGroupSessionRow)
                .where(DemoGroupSessionRow.institution_id == institution_id)
                .order_by(DemoGroupSessionRow.created_at.desc())
            ).all()

            # Resolve strict ownership / assignment scope
            allowed_invig_ids: list[UUID] = []
            if role_lower == "invigilator":
                resolved = resolve_invigilator_identity_ids(
                    session,
                    institution_id,
                    user_id=user_id,
                    user_email=user_email,
                )
                for uid in [*(invigilator_ids or []), *resolved]:
                    if uid not in allowed_invig_ids:
                        allowed_invig_ids.append(uid)
                scoped_sessions = [
                    s for s in all_inst_sessions
                    if s.primary_invigilator_id in allowed_invig_ids
                ]
            else:
                scoped_sessions = list(all_inst_sessions)

            # Check whether this is an Aggregate Session History/Analytics query
            in_text_ref, has_in_text_ref = QueryOptimizer._extract_session_reference(q_raw, explicit_session_code=None)
            is_aggregate = QueryOptimizer.is_aggregate_session_query(q_raw)

            if is_aggregate and not has_in_text_ref:
                return self._answer_aggregate_sessions_query(scoped_sessions, q_raw, q_lower, role_lower)

            # Individual session resolution
            target_ref = in_text_ref if has_in_text_ref else (
                str(session_identifier).strip().upper() if session_identifier else None
            )

            if target_ref:
                # 1. Cross-tenant check first
                match_any = session.scalar(
                    select(DemoGroupSessionRow).where(
                        or_(
                            DemoGroupSessionRow.session_code == target_ref,
                            func.cast(DemoGroupSessionRow.id, type_=String) == target_ref,
                        )
                    )
                )
                if match_any and match_any.institution_id != institution_id:
                    return SessionQAResponse(
                        session_code=target_ref,
                        student_name="Restricted",
                        exam_title="Restricted",
                        question=q_raw,
                        answer=f"Access Denied: Examination session '{target_ref}' belongs to another institution.",
                        citations=[],
                        video_timecodes=[],
                        compliance_score=0.0,
                        human_review_status="CROSS_TENANT_DENIED",
                        is_grounded=True,
                        model_used="tenant_guard",
                        relevance_score=0.0,
                        has_relevant_evidence=False,
                    )

                # 2. If found in same institution but belongs to another invigilator -> ACCESS_DENIED
                if match_any and role_lower == "invigilator" and match_any.primary_invigilator_id not in allowed_invig_ids:
                    return SessionQAResponse(
                        session_code=match_any.session_code,
                        student_name="Restricted",
                        exam_title="Restricted",
                        question=q_raw,
                        answer=f"Access Denied: You are not assigned to examination session '{match_any.session_code}'.",
                        citations=[],
                        video_timecodes=[],
                        compliance_score=0.0,
                        human_review_status="ACCESS_DENIED",
                        is_grounded=True,
                        model_used="assignment_guard",
                        relevance_score=0.0,
                        has_relevant_evidence=False,
                    )

                target_sess = next(
                    (s for s in scoped_sessions if s.session_code.upper() == target_ref or str(s.id).upper() == target_ref),
                    None,
                )
                if target_sess is None:
                    return SessionQAResponse(
                        session_code=target_ref,
                        student_name="Unknown",
                        exam_title="Unknown",
                        question=q_raw,
                        answer=f"Examination session '{target_ref}' was not found in authorized records.",
                        citations=[],
                        video_timecodes=[],
                        compliance_score=0.0,
                        human_review_status="RECORD_NOT_FOUND",
                        is_grounded=True,
                        model_used="database_session_intelligence",
                        relevance_score=0.0,
                        has_relevant_evidence=False,
                        retrieval_mode="INDIVIDUAL_SESSION",
                    )

                return self._answer_target_session_query(session, target_sess, q_raw, q_lower)

            if not scoped_sessions:
                return SessionQAResponse(
                    session_code="NONE",
                    student_name="N/A",
                    exam_title="N/A",
                    question=q_raw,
                    answer="No examination sessions exist in your authorized records.",
                    citations=[],
                    video_timecodes=[],
                    compliance_score=1.0,
                    human_review_status="NO_DATA",
                    is_grounded=True,
                    model_used="database_session_intelligence",
                    relevance_score=0.0,
                    has_relevant_evidence=False,
                )

            # Pattern matching when no session ID was explicitly passed
            if any(p in q_lower for p in ("not yet accepted", "not accepted", "pending acceptance", "pending duty", "unaccepted", "invigilators have not yet")):
                pending = [s for s in scoped_sessions if s.assignment_status == "PENDING"]
                if not pending:
                    ans = "All assigned invigilators have responded to and accepted their scheduled duties."
                else:
                    lines = [f"Pending Invigilator Duty Acceptances ({len(pending)}):"]
                    for ps in pending:
                        lines.append(
                            f"- {ps.session_code} ({ps.title}): Assigned to {ps.primary_invigilator_name or 'Unassigned'} | Scheduled: {self._format_dt(ps.scheduled_start, ps.timezone or 'UTC')}"
                        )
                    ans = "\n".join(lines)
                return SessionQAResponse(
                    session_code=pending[0].session_code if pending else "ALL",
                    student_name="Faculty Duty Registry",
                    exam_title="Duty Acceptance Review",
                    question=q_raw,
                    answer=ans,
                    citations=[],
                    video_timecodes=[],
                    compliance_score=1.0,
                    human_review_status="INFORMATIONAL",
                    is_grounded=True,
                    model_used="database_session_intelligence",
                    relevance_score=0.90,
                    has_relevant_evidence=True,
                    retrieval_mode="AGGREGATE_SESSIONS",
                )

            # Date queries (today / tomorrow / yesterday)
            if any(w in q_lower for w in ("tomorrow", "today", "yesterday")):
                now_utc = datetime.now(timezone.utc)
                if "tomorrow" in q_lower:
                    target_date = (now_utc + timedelta(days=1)).date()
                    label = f"tomorrow ({target_date.isoformat()})"
                elif "yesterday" in q_lower:
                    target_date = (now_utc - timedelta(days=1)).date()
                    label = f"yesterday ({target_date.isoformat()})"
                else:
                    target_date = now_utc.date()
                    label = f"today ({target_date.isoformat()})"
                matches = [s for s in scoped_sessions if s.scheduled_start and self._effective_session_dt(s).date() == target_date]
                if not matches:
                    ans = f"No authorized examination sessions are scheduled for {label}."
                else:
                    lines = [f"Scheduled Sessions for {label} ({len(matches)}):"]
                    for ms in matches:
                        lines.append(f"- {ms.session_code} ({ms.title}): {ms.status}, Invigilator: {ms.primary_invigilator_name}")
                    ans = "\n".join(lines)
                return SessionQAResponse(
                    session_code=matches[0].session_code if matches else "DATE_QUERY",
                    student_name="Institutional Schedule",
                    exam_title="Examination Schedule",
                    question=q_raw,
                    answer=ans,
                    citations=[],
                    video_timecodes=[],
                    compliance_score=1.0,
                    human_review_status="INFORMATIONAL",
                    is_grounded=True,
                    model_used="database_session_intelligence",
                    relevance_score=0.90,
                    has_relevant_evidence=True,
                    retrieval_mode="AGGREGATE_SESSIONS",
                )

            # Attendance / absent ask with no explicit session_code -> scope safely to latest authorized session if only 1 or ask clearly
            if any(k in q_lower for k in ("absent", "attendance", "present", "failed face", "not verified", "missed the examination")):
                if len(scoped_sessions) == 1:
                    return self._answer_target_session_query(session, scoped_sessions[0], q_raw, q_lower)
                # Pick latest LIVE/COMPLETED session cleanly and name which session
                live_comp = [s for s in scoped_sessions if s.status.upper() in ("COMPLETED", "LIVE", "IN_PROGRESS")]
                target = live_comp[0] if live_comp else scoped_sessions[0]
                return self._answer_target_session_query(session, target, q_raw, q_lower)

            # Cancellation / Decline / Reassignment
            if any(p in q_lower for p in ("cancel", "cancelled", "canceled", "cancellation")):
                canceled = [s for s in scoped_sessions if s.status.upper() in ("CANCELLED", "CANCELED")]
                if not canceled:
                    return SessionQAResponse(
                        session_code="NONE",
                        student_name="N/A",
                        exam_title="Examination",
                        question=q_raw,
                        answer="No canceled examination sessions were found in your authorized records.",
                        citations=[],
                        video_timecodes=[],
                        compliance_score=1.0,
                        human_review_status="INFORMATIONAL",
                        is_grounded=True,
                        model_used="database_session_intelligence",
                        relevance_score=0.88,
                        has_relevant_evidence=True,
                        retrieval_mode="AGGREGATE_SESSIONS",
                    )
                return self._answer_target_session_query(session, canceled[0], q_raw, q_lower)

            if any(p in q_lower for p in ("decline", "declined", "refuse", "rejected duty")):
                declined = [s for s in scoped_sessions if s.assignment_status == "DECLINED" or s.decline_reason]
                if not declined:
                    ans = "No declined invigilator assignments match your authorized records."
                else:
                    d = declined[0]
                    ans = f"{d.primary_invigilator_name} declined duty for {d.session_code} ({d.title}). Reason: {d.decline_reason or 'Not recorded'}."
                return SessionQAResponse(
                    session_code=declined[0].session_code if declined else "NONE",
                    student_name="Faculty Duty",
                    exam_title="Duty Review",
                    question=q_raw,
                    answer=ans,
                    citations=[],
                    video_timecodes=[],
                    compliance_score=1.0,
                    human_review_status="INFORMATIONAL",
                    is_grounded=True,
                    model_used="database_session_intelligence",
                    relevance_score=0.88,
                    has_relevant_evidence=True,
                    retrieval_mode="AGGREGATE_SESSIONS",
                )

            # Course code or title keyword lookup across authorized sessions
            for s in scoped_sessions:
                if s.course_code and s.course_code.lower() in q_lower:
                    return self._answer_target_session_query(session, s, q_raw, q_lower)

            overview_phrases = (
                "what sessions", "which sessions", "list sessions", "all sessions",
                "examination sessions", "sessions exist", "show sessions", "session overview",
                "sessions overview", "scheduled sessions", "scheduled exams", "which exams",
                "what exams exist", "how many sessions",
            )
            if any(ph in q_lower for ph in overview_phrases) or q_lower in ("sessions", "session list", "list exams"):
                return self._answer_aggregate_sessions_query(scoped_sessions, q_raw, q_lower, role_lower)

            return SessionQAResponse(
                session_code="OUT_OF_CONTEXT",
                student_name="N/A",
                exam_title="N/A",
                question=q_raw,
                answer="No matching group session records apply to this inquiry.",
                citations=[],
                video_timecodes=[],
                compliance_score=0.0,
                human_review_status="OUT_OF_CONTEXT",
                is_grounded=False,
                model_used="database_session_intelligence",
                relevance_score=0.0,
                has_relevant_evidence=False,
            )
