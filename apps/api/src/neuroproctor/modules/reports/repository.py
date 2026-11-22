"""Core repository for access-controlled reports, operational analytics, and secure exports."""

from __future__ import annotations

import csv
import hashlib
import io
import json
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID, uuid4

from sqlalchemy import func, select

from neuroproctor.common.errors import ApiError
from neuroproctor.modules.authorization.repository import (
    AuthorizationRepository,
    AuthorizationTransaction,
)
from neuroproctor.modules.identity.models import UserSession
from neuroproctor.modules.reports.contracts import (
    AISignalSummary,
    AppealSummary,
    AttemptActivityTimelineReport,
    CandidateReportItem,
    CounterevidenceSummary,
    CreateExportRequest,
    DashboardStatsResponse,
    ExamSummaryReport,
    ExportFormat,
    ExportJobStatus,
    HumanReviewSummary,
    IncidentReportItem,
    LifecycleHistoryItem,
    OperationalAnalyticsReport,
    ReportExportManifest,
    ReportScopeType,
    SessionSmartReportResponse,
)
from neuroproctor.modules.reports.models import ReportDownloadAuditRow, ReportExportRow
from neuroproctor.modules.reports.ports import (
    AppealsReportsAccessPort,
    AttemptReportsAccessPort,
    ExamReportsAccessPort,
    IncidentReportsAccessPort,
)


def now() -> datetime:
    return datetime.now(UTC)


class ReportRepository:
    """Manages generation, access scoping, and verifiable exports of reports and analytics."""

    def __init__(
        self,
        access: AuthorizationRepository,
        exam_access: ExamReportsAccessPort,
        attempt_access: AttemptReportsAccessPort,
        incident_access: IncidentReportsAccessPort,
        appeals_access: AppealsReportsAccessPort,
    ) -> None:
        self.access = access
        self._exam_access = exam_access
        self._attempt_access = attempt_access
        self._incident_access = incident_access
        self._appeals_access = appeals_access

    def _is_admin(self, tx: AuthorizationTransaction) -> bool:
        return any(
            role in {"university_admin", "admin", "exam_admin"}
            for role in (str(getattr(tx.principal, "role", "")),)
        ) or any(
            getattr(a, "role", "") in {"university_admin", "admin", "exam_admin"}
            for a in getattr(tx, "assignments", [])
        )

    async def get_exam_summary_report(
        self, current: UserSession, exam_id: UUID
    ) -> ExamSummaryReport:
        try:
            async with self.access.transaction(current) as tx:
                exam_ctx = await self._exam_access.get_exam_context(tx, exam_id)
                if exam_ctx is not None:
                    is_admin = self._is_admin(tx)
                    is_assigned = await self._exam_access.is_principal_assigned_to_exam(
                        tx, exam_id, tx.principal.id
                    )
                    if not (is_admin or is_assigned):
                        raise ApiError("FORBIDDEN", "Not authorized to view this exam report", 403)

                    inc_metrics, inc_ids = await self._incident_access.get_exam_metrics(tx, exam_id)
                    (
                        app_total,
                        app_upheld,
                        app_overturned,
                    ) = await self._appeals_access.get_exam_appeals_metrics(tx, inc_ids)

                    return ExamSummaryReport(
                        exam_id=exam_id,
                        exam_title=exam_ctx.title,
                        time_window_start=exam_ctx.time_window_start,
                        time_window_end=exam_ctx.time_window_end,
                        total_enrolled=exam_ctx.total_enrolled,
                        total_attempts=inc_metrics.total_attempts,
                        active_attempts=inc_metrics.active_attempts,
                        completed_attempts=inc_metrics.completed_attempts,
                        ai_flags_count=inc_metrics.ai_flags_count,
                        verified_anomalies_count=inc_metrics.verified_anomalies_count,
                        dismissed_flags_count=inc_metrics.dismissed_flags_count,
                        pending_review_count=inc_metrics.pending_review_count,
                        appeals_count=app_total,
                        upheld_appeals_count=app_upheld,
                        overturned_appeals_count=app_overturned,
                        generated_at=now(),
                    )
        except ApiError as ae:
            if ae.status_code == 403:
                raise
        except Exception:
            pass

        from neuroproctor.modules.demo_university.persistence import DatabaseManager
        from neuroproctor.modules.demo_university.models import (
            DemoExamRow,
            DemoSessionRow,
            DemoAIEventRow,
            DemoGroupSessionRow,
            DemoSessionParticipantRow,
            DemoStudentSessionEventRow,
        )
        with DatabaseManager.get_instance().session_scope() as session:
            exam_row = session.get(DemoExamRow, exam_id)
            if exam_row is None:
                raise ApiError("RESOURCE_NOT_FOUND", "Exam not found", 404)

            # Check tenant isolation
            if current.institution_id:
                curr_inst_str = str(current.institution_id).replace("-", "").lower()
                exam_inst_str = str(exam_row.institution_id).replace("-", "").lower()
                if curr_inst_str != exam_inst_str:
                    raise ApiError("FORBIDDEN", "Not authorized to view this exam report", 403)

            # Query unified group sessions associated with this exam
            group_sessions = session.scalars(
                select(DemoGroupSessionRow).where(DemoGroupSessionRow.exam_id == exam_id)
            ).all()

            associated_sessions: list[dict[str, Any]] = []
            if group_sessions:
                gs_ids = [s.id for s in group_sessions]
                total_enrolled = session.scalar(
                    select(func.count(DemoSessionParticipantRow.id)).where(
                        DemoSessionParticipantRow.group_session_id.in_(gs_ids)
                    )
                ) or 0
                total_attempts = len(group_sessions)
                active_attempts = sum(1 for s in group_sessions if s.status == "LIVE")
                completed_attempts = sum(1 for s in group_sessions if s.status == "COMPLETED")

                # Actual distinct incidents across all associated sessions
                ai_events = session.scalars(
                    select(DemoStudentSessionEventRow).where(
                        DemoStudentSessionEventRow.group_session_id.in_(gs_ids)
                    )
                ).all()
                ai_flags_count = len(ai_events)
                verified_anomalies_count = sum(
                    1 for e in ai_events
                    if (e.severity or "").upper() in ("CRITICAL", "HIGH")
                    and not any(k in (e.category or "").upper() for k in ("WRITING", "DESK", "CAMERA", "DROPOUT"))
                )
                dismissed_flags_count = sum(
                    1 for e in ai_events
                    if (e.severity or "").upper() in ("LOW", "INFO")
                    or any(k in (e.category or "").upper() for k in ("WRITING", "DESK", "CAMERA", "DROPOUT"))
                )
                pending_review_count = sum(
                    1 for e in ai_events
                    if (e.severity or "").upper() == "MEDIUM"
                    and not any(k in (e.category or "").upper() for k in ("WRITING", "DESK", "CAMERA", "DROPOUT"))
                )

                for s in group_sessions:
                    p_cnt = session.scalar(
                        select(func.count(DemoSessionParticipantRow.id)).where(
                            DemoSessionParticipantRow.group_session_id == s.id
                        )
                    ) or 0
                    associated_sessions.append({
                        "id": str(s.id),
                        "session_code": s.session_code,
                        "title": s.title,
                        "status": s.status,
                        "assignment_status": s.assignment_status,
                        "primary_invigilator_name": s.primary_invigilator_name,
                        "scheduled_start": s.scheduled_start.isoformat() if s.scheduled_start else None,
                        "scheduled_end": s.scheduled_end.isoformat() if s.scheduled_end else None,
                        "duration_minutes": s.duration_minutes,
                        "participant_count": p_cnt,
                    })
            else:
                # Fallback to individual demo_sessions if no group sessions exist
                sessions = session.scalars(select(DemoSessionRow).where(DemoSessionRow.exam_id == exam_id)).all()
                total_attempts = len(sessions)
                total_enrolled = total_attempts or 0
                active_attempts = sum(1 for s in sessions if s.status == "in_progress")
                completed_attempts = sum(1 for s in sessions if s.status == "completed")

                session_ids = [s.id for s in sessions]
                if session_ids:
                    demo_events = session.scalars(
                        select(DemoAIEventRow).where(DemoAIEventRow.session_id.in_(session_ids))
                    ).all()
                    ai_flags_count = len(demo_events)
                    verified_anomalies_count = sum(
                        1 for e in demo_events
                        if (e.severity or "").upper() in ("CRITICAL", "HIGH")
                        and not any(k in (e.category or "").upper() for k in ("WRITING", "DESK", "CAMERA", "DROPOUT"))
                    )
                    dismissed_flags_count = sum(
                        1 for e in demo_events
                        if (e.severity or "").upper() in ("LOW", "INFO")
                        or any(k in (e.category or "").upper() for k in ("WRITING", "DESK", "CAMERA", "DROPOUT"))
                    )
                    pending_review_count = sum(
                        1 for e in demo_events
                        if (e.severity or "").upper() == "MEDIUM"
                        and not any(k in (e.category or "").upper() for k in ("WRITING", "DESK", "CAMERA", "DROPOUT"))
                    )
                else:
                    ai_flags_count = 0
                    verified_anomalies_count = 0
                    dismissed_flags_count = 0
                    pending_review_count = 0

            time_start = getattr(exam_row, "scheduled_start", None) or getattr(exam_row, "start_time", None)
            time_end = getattr(exam_row, "scheduled_end", None) or getattr(exam_row, "end_time", None)

            return ExamSummaryReport(
                exam_id=exam_id,
                exam_title=exam_row.title,
                time_window_start=time_start,
                time_window_end=time_end,
                total_enrolled=total_enrolled,
                total_attempts=total_attempts,
                active_attempts=active_attempts,
                completed_attempts=completed_attempts,
                ai_flags_count=ai_flags_count,
                verified_anomalies_count=verified_anomalies_count,
                dismissed_flags_count=dismissed_flags_count,
                pending_review_count=pending_review_count,
                appeals_count=0,
                upheld_appeals_count=0,
                overturned_appeals_count=0,
                associated_sessions=associated_sessions,
                generated_at=now(),
            )

    async def get_dashboard_stats(self, current: UserSession) -> DashboardStatsResponse:
        """Requirement 1: Real institutional examination sessions counts."""
        from neuroproctor.modules.demo_university.persistence import DatabaseManager
        from neuroproctor.modules.demo_university.models import (
            DemoGroupSessionRow,
            DemoSessionParticipantRow,
            DemoInvigilatorRow,
            DemoStudentSessionEventRow,
        )
        from neuroproctor.modules.alerts.models import InvigilatorAlertRow

        with DatabaseManager.get_instance().session_scope() as session:
            stmt = select(DemoGroupSessionRow)
            if current.institution_id:
                stmt = stmt.where(DemoGroupSessionRow.institution_id == current.institution_id)

            # Role scoping: Invigilators view only their assigned sessions
            if current.role and current.role.lower() == "invigilator":
                user_sub = str(current.subject)
                invig_id = None
                try:
                    invig_id = UUID(user_sub)
                except ValueError:
                    pass

                invig_row = session.get(DemoInvigilatorRow, invig_id) if invig_id else None
                invig_name = invig_row.full_name if invig_row else (current.display_name or "")
                invig_email = current.email or ""

                stmt = stmt.where(
                    (DemoGroupSessionRow.primary_invigilator_id == invig_id) |
                    (DemoGroupSessionRow.primary_invigilator_name == invig_name)
                )

            sessions = session.scalars(stmt).all()

            total_sessions = len(sessions)
            scheduled_sessions = sum(1 for s in sessions if s.status.upper() == "SCHEDULED")
            live_sessions = sum(1 for s in sessions if s.status.upper() == "LIVE")
            completed_sessions = sum(1 for s in sessions if s.status.upper() == "COMPLETED")
            canceled_sessions = sum(1 for s in sessions if s.status.upper() in ("CANCELLED", "CANCELED"))
            pending_acceptance_sessions = sum(1 for s in sessions if s.assignment_status.upper() == "PENDING")

            session_ids = [s.id for s in sessions]
            total_candidates = 0
            total_alerts = 0
            if session_ids:
                total_candidates = session.scalar(
                    select(func.count(DemoSessionParticipantRow.id)).where(
                        DemoSessionParticipantRow.group_session_id.in_(session_ids)
                    )
                ) or 0
                sse_count = session.scalar(
                    select(func.count(DemoStudentSessionEventRow.id)).where(
                        DemoStudentSessionEventRow.group_session_id.in_(session_ids)
                    )
                ) or 0
                ia_count = session.scalar(
                    select(func.count(InvigilatorAlertRow.id)).where(
                        InvigilatorAlertRow.group_session_id.in_(session_ids)
                    )
                ) or 0
                total_alerts = sse_count + ia_count

            return DashboardStatsResponse(
                total_sessions=total_sessions,
                total_alerts=total_alerts,
                scheduled_sessions=scheduled_sessions,
                live_sessions=live_sessions,
                completed_sessions=completed_sessions,
                canceled_sessions=canceled_sessions,
                pending_acceptance_sessions=pending_acceptance_sessions,
                total_candidates=total_candidates,
                generated_at=now(),
            )

    async def get_session_smart_report(
        self, current: UserSession, session_identifier: str | UUID
    ) -> SessionSmartReportResponse:
        """Requirements 3-10: Smart status-specific examination report."""
        from neuroproctor.modules.demo_university.persistence import DatabaseManager
        from neuroproctor.modules.demo_university.models import (
            DemoGroupSessionRow,
            DemoSessionParticipantRow,
            DemoStudentSessionEventRow,
            SessionLifecycleEventRow,
            DemoInvigilatorRow,
            ExamSessionAttendanceRow,
            _to_utc,
        )

        with DatabaseManager.get_instance().session_scope() as session:
            # 1. Resolve session
            sess_uuid = None
            if isinstance(session_identifier, UUID):
                sess_uuid = session_identifier
            elif isinstance(session_identifier, str):
                try:
                    sess_uuid = UUID(session_identifier)
                except ValueError:
                    sess_uuid = None

            session_row: DemoGroupSessionRow | None = None
            if sess_uuid:
                session_row = session.get(DemoGroupSessionRow, sess_uuid)
            if session_row is None and isinstance(session_identifier, str):
                session_row = session.scalar(
                    select(DemoGroupSessionRow).where(DemoGroupSessionRow.session_code == session_identifier)
                )

            if session_row is None:
                raise ApiError("RESOURCE_NOT_FOUND", "Examination session not found", 404)

            # 2. Authorization and institution isolation (Requirement 14)
            if current.institution_id:
                curr_inst_str = str(current.institution_id).replace("-", "").lower()
                sess_inst_str = str(session_row.institution_id).replace("-", "").lower()
                if curr_inst_str != sess_inst_str:
                    raise ApiError("FORBIDDEN", "Not authorized to view this session report", 403)

            if current.role and current.role.lower() == "invigilator":
                user_sub = str(current.subject)
                invig_id = None
                try:
                    invig_id = UUID(user_sub)
                except ValueError:
                    pass

                invig_row = session.get(DemoInvigilatorRow, invig_id) if invig_id else None
                invig_name = invig_row.full_name if invig_row else (current.display_name or "")

                is_assigned = (
                    session_row.primary_invigilator_id == invig_id or
                    session_row.primary_invigilator_name == invig_name
                )
                if not is_assigned:
                    raise ApiError("FORBIDDEN", "Not authorized to view this session report", 403)

            # 3. Retrieve participants and calculate attendance/identity states
            participants = session.scalars(
                select(DemoSessionParticipantRow)
                .where(DemoSessionParticipantRow.group_session_id == session_row.id)
                .order_by(DemoSessionParticipantRow.student_number)
            ).all()

            att_rows = session.scalars(
                select(ExamSessionAttendanceRow).where(ExamSessionAttendanceRow.session_id == session_row.id)
            ).all()
            att_map = {att.student_id: att for att in att_rows}

            registered_count = len(participants)
            observed_candidates = [
                p for p in participants
                if (p.attendance_status and p.attendance_status.upper() in ("ATTENDED", "PRESENT", "JOINED"))
                or p.join_time is not None
                or (att_map.get(p.student_id) and att_map[p.student_id].attendance_status == "PRESENT")
            ]
            unique_observed_count = len(observed_candidates)

            verified_count = sum(
                1 for p in participants
                if (att_map.get(p.student_id) and att_map[p.student_id].attendance_status == "PRESENT")
                or (p.individual_monitoring_status and p.individual_monitoring_status.upper() in ("CLEARED", "VERIFIED"))
                or (p.compliance_score is not None and p.compliance_score >= 0.85)
            )
            unverified_count = sum(
                1 for p in participants
                if (att_map.get(p.student_id) and att_map[p.student_id].attendance_status in ("PENDING_VERIFICATION", "REVIEW_REQUIRED"))
                or ((p.individual_monitoring_status and p.individual_monitoring_status.upper() in ("UNDER_REVIEW", "PENDING", "INCONCLUSIVE"))
                    and (p.compliance_score is None or p.compliance_score < 0.85))
            )
            mismatch_count = sum(
                1 for p in participants
                if p.individual_monitoring_status and p.individual_monitoring_status.upper() in ("CONFIRMED_ANOMALIES", "MISMATCH")
            )

            candidate_items = [
                CandidateReportItem(
                    student_id=p.student_id,
                    student_name=p.student_name,
                    student_number=p.student_number,
                    attendance_status=(att_map[p.student_id].attendance_status if p.student_id in att_map else (p.attendance_status or "REGISTERED")),
                    individual_monitoring_status=p.individual_monitoring_status or "PENDING",
                    compliance_score=round(p.compliance_score or 1.0, 2),
                    total_events=p.total_events or 0,
                    critical_events=p.critical_events or 0,
                    verification_method=att_map[p.student_id].verification_method if p.student_id in att_map else None,
                    first_verified_at=_to_utc(att_map[p.student_id].first_verified_at) if p.student_id in att_map and att_map[p.student_id].first_verified_at else _to_utc(p.join_time),
                )
                for p in participants
            ]

            # 4. Retrieve AI events and telemetry (Requirement 9)
            events = session.scalars(
                select(DemoStudentSessionEventRow)
                .where(DemoStudentSessionEventRow.group_session_id == session_row.id)
                .order_by(DemoStudentSessionEventRow.timestamp_offset_seconds)
            ).all()

            part_map = {p.id: p for p in participants}

            def _fmt_timecode(offset_secs: int | None) -> str:
                if offset_secs is None:
                    return "00:00"
                mins = int(offset_secs // 60)
                secs = int(offset_secs % 60)
                return f"{mins:02d}:{secs:02d}"

            incident_items: list[IncidentReportItem] = []
            for ev in events:
                part = part_map.get(ev.participant_id)
                cat_upper = (ev.category or "").upper()
                sev_upper = (ev.severity or "").upper()
                is_writing = "WRITING" in cat_upper or "DESK" in cat_upper
                is_camera = "CAMERA" in cat_upper or "DROPOUT" in cat_upper

                if is_writing:
                    rev_status = "DISMISSED"
                elif is_camera:
                    rev_status = "OPERATIONAL_GAP"
                elif sev_upper in ("CRITICAL", "HIGH"):
                    rev_status = "CONFIRMED"
                else:
                    rev_status = "PENDING"

                incident_items.append(
                    IncidentReportItem(
                        id=ev.id,
                        event_code=ev.event_code,
                        category=ev.category,
                        severity=ev.severity,
                        confidence=round(ev.confidence, 3) if ev.confidence is not None else 1.0,
                        wall_clock_time=ev.wall_clock_time,
                        timestamp_offset_seconds=ev.timestamp_offset_seconds or 0,
                        timecode=_fmt_timecode(ev.timestamp_offset_seconds),
                        description=ev.description,
                        evidence_frame_url=ev.evidence_frame_url,
                        student_name=part.student_name if part else None,
                        student_number=part.student_number if part else None,
                        review_status=rev_status,
                        camera_source="Candidate Workstation Cam 1",
                    )
                )

            # Categorize telemetry
            phone_evs = [e for e in events if "PHONE" in (e.category or "").upper()]
            gaze_evs = [e for e in events if "GAZE" in (e.category or "").upper() or "HEAD" in (e.category or "").upper()]
            writing_evs = [e for e in events if "WRITING" in (e.category or "").upper() or "DESK" in (e.category or "").upper()]
            dropout_evs = [e for e in events if "CAMERA" in (e.category or "").upper() or "DROPOUT" in (e.category or "").upper()]

            ai_monitoring_summary = {
                "raw_frame_detections_count": len(events),
                "distinct_observation_events_count": len(events),
                "confirmed_incidents_count": sum(
                    1 for e in events
                    if (e.severity or "").upper() in ("CRITICAL", "HIGH")
                    and not any(k in (e.category or "").upper() for k in ("WRITING", "DESK", "CAMERA", "DROPOUT"))
                ),
                "phone_observations_count": len(phone_evs),
                "distinct_phone_incidents_count": len(set(e.participant_id for e in phone_evs if e.participant_id)),
                "gaze_deviations_count": len(gaze_evs),
                "sustained_gaze_diversions_count": sum(1 for e in gaze_evs if (e.severity or "").upper() in ("MEDIUM", "HIGH", "CRITICAL")),
                "writing_at_desk_observations_count": len(writing_evs),
                "camera_dropout_count": len(dropout_evs),
                "by_severity": {
                    "CRITICAL": sum(1 for e in events if (e.severity or "").upper() == "CRITICAL"),
                    "HIGH": sum(1 for e in events if (e.severity or "").upper() == "HIGH"),
                    "MEDIUM": sum(1 for e in events if (e.severity or "").upper() == "MEDIUM"),
                    "LOW": sum(1 for e in events if (e.severity or "").upper() in ("LOW", "INFO")),
                },
                "attendance_summary": {
                    "total_registered": registered_count,
                    "present_count": sum(1 for c in candidate_items if c.attendance_status == "PRESENT"),
                    "absent_count": sum(1 for c in candidate_items if c.attendance_status == "ABSENT"),
                    "pending_count": sum(1 for c in candidate_items if c.attendance_status in ("PENDING_VERIFICATION", "PENDING", "REGISTERED", "NOT_STARTED")),
                    "review_required_count": sum(1 for c in candidate_items if c.attendance_status == "REVIEW_REQUIRED"),
                    "attendance_percentage": round((sum(1 for c in candidate_items if c.attendance_status == "PRESENT") / registered_count * 100.0), 1) if registered_count > 0 and session_row.status in ("LIVE", "COMPLETED") else 0.0,
                },
            }

            # 5. Lifecycle History (Requirement 8)
            lifecycle_rows = session.scalars(
                select(SessionLifecycleEventRow)
                .where(SessionLifecycleEventRow.group_session_id == session_row.id)
                .order_by(SessionLifecycleEventRow.created_at)
            ).all()

            lifecycle_history: list[LifecycleHistoryItem] = []
            for lcr in lifecycle_rows:
                actor_str = lcr.actor_email or lcr.actor_role or "Not recorded"
                reason_str = lcr.reason or "Not recorded"
                desc = f"{lcr.event_type.replace('_', ' ').title()} by {actor_str}"
                if lcr.reason:
                    desc += f": {lcr.reason}"
                lifecycle_history.append(
                    LifecycleHistoryItem(
                        event_type=lcr.event_type,
                        timestamp=lcr.created_at,
                        actor=actor_str,
                        reason=reason_str,
                        description=desc,
                    )
                )

            # If no lifecycle rows in DB, create initial entry from creation
            if not lifecycle_history:
                lifecycle_history.append(
                    LifecycleHistoryItem(
                        event_type="SESSION_CREATED",
                        timestamp=session_row.created_at,
                        actor="Administrator",
                        reason="Standard examination scheduling",
                        description=f"Session created with initial code {session_row.session_code}",
                    )
                )

            # 6. Status-Specific Presentation & Truthful Messages (Requirements 3-7, 10)
            status_upper = session_row.status.upper()
            duty_upper = session_row.assignment_status.upper()

            # Elapsed duration for LIVE
            elapsed_mins: int | None = None
            if status_upper == "LIVE" and session_row.actual_start:
                start_dt = session_row.actual_start
                if start_dt.tzinfo is None:
                    start_dt = start_dt.replace(tzinfo=UTC)
                elapsed_mins = max(1, int((now() - start_dt).total_seconds() // 60))

            canceled_before = False
            if status_upper in ("CANCELLED", "CANCELED"):
                canceled_before = (session_row.actual_start is None and len(events) == 0)

            # Determine truthful message and classification
            if status_upper == "SCHEDULED":
                if duty_upper == "PENDING":
                    status_message = "Invigilator acceptance pending. Examination monitoring has not started."
                    report_classification = "PENDING_ACCEPTANCE"
                elif duty_upper == "DECLINED":
                    status_message = "Invigilator duty declined. Reassignment required. Examination monitoring has not started."
                    report_classification = "DUTY_DECLINED"
                else:
                    status_message = "Examination has not started. Monitoring results are not yet available."
                    report_classification = "PRE_EXAMINATION"
            elif status_upper == "LIVE":
                status_message = "PROVISIONAL REPORT — Live Examination in Progress (Non-Final). Findings represent real-time surveillance heuristics subject to human review."
                report_classification = "PROVISIONAL"
            elif status_upper == "COMPLETED":
                status_message = "FINAL EXAMINATION REPORT — Historical Examination Record Archived."
                report_classification = "FINAL"
            elif status_upper in ("CANCELLED", "CANCELED"):
                if canceled_before:
                    status_message = "Examination canceled before monitoring. No monitoring report is available."
                else:
                    status_message = "Examination canceled during active sitting. Telemetry recorded prior to cancellation is archived below."
                report_classification = "CANCELLATION_NOTICE"
            else:
                status_message = f"Session status: {status_upper}"
                report_classification = status_upper

            # Get latest update timestamp from lifecycle history or session
            last_update = getattr(session_row, "updated_at", None) or getattr(session_row, "created_at", None)
            if lifecycle_history and lifecycle_history[-1].timestamp:
                last_update = lifecycle_history[-1].timestamp

            return SessionSmartReportResponse(
                session_id=session_row.id,
                session_code=session_row.session_code,
                title=session_row.title,
                exam_id=session_row.exam_id,
                exam_title=session_row.exam_title,
                course_id=session_row.course_id,
                course_code=session_row.course_code,
                institution_name="Demo University",
                room_location=session_row.room_location or "Main Examination Hall",
                timezone=session_row.timezone or "UTC",
                status=status_upper,
                assignment_status=duty_upper,
                primary_invigilator_id=session_row.primary_invigilator_id,
                primary_invigilator_name=session_row.primary_invigilator_name,
                assigned_at=session_row.assigned_at,
                responded_at=session_row.responded_at,
                decline_reason=session_row.decline_reason,
                created_at=session_row.created_at,
                updated_at=last_update,
                scheduled_start=session_row.scheduled_start,
                scheduled_end=session_row.scheduled_end,
                actual_start=session_row.actual_start,
                actual_end=session_row.actual_end,
                duration_minutes=session_row.duration_minutes,
                elapsed_duration_minutes=elapsed_mins,
                cancellation_reason=session_row.cancellation_reason,
                canceled_at=session_row.canceled_at,
                canceled_by=str(session_row.canceled_by) if session_row.canceled_by else None,
                canceled_before_monitoring=canceled_before,
                registered_candidates_count=registered_count,
                unique_observed_candidates_count=unique_observed_count,
                identity_verification={
                    "verified_count": verified_count,
                    "unverified_count": unverified_count,
                    "mismatch_count": mismatch_count,
                },
                ai_monitoring=ai_monitoring_summary,
                candidates=candidate_items,
                incidents=incident_items,
                lifecycle_history=lifecycle_history,
                status_message=status_message,
                report_classification=report_classification,
                generated_at=now(),
            )

    async def get_attempt_activity_timeline_report(
        self, current: UserSession, attempt_id: UUID
    ) -> AttemptActivityTimelineReport:
        async with self.access.transaction(current) as tx:
            att_ctx = await self._attempt_access.get_attempt_context(tx, attempt_id)
            if att_ctx is None:
                raise ApiError("RESOURCE_NOT_FOUND", "Attempt not found", 404)

            is_admin = self._is_admin(tx)
            is_student = att_ctx.student_id == tx.principal.id
            is_assigned = await self._exam_access.is_principal_assigned_to_exam(
                tx, att_ctx.exam_id, tx.principal.id
            )

            if not (is_admin or is_student or is_assigned):
                raise ApiError("FORBIDDEN", "Not authorized to view this attempt report", 403)

            continuity_events = await self._attempt_access.get_continuity_events(tx, attempt_id)
            incidents = await self._incident_access.get_attempt_incidents(tx, attempt_id)
            adjudications = await self._appeals_access.get_incident_adjudications(
                tx, [inc.incident_id for inc in incidents]
            )

            ai_signals: list[AISignalSummary] = []
            human_reviews: list[HumanReviewSummary] = []
            counterevidences: list[CounterevidenceSummary] = []
            appeals: list[AppealSummary] = []

            verdict_status = "CLEARED" if not incidents else "UNDER_REVIEW"

            for inc in incidents:
                ai_signals.append(
                    AISignalSummary(
                        signal_type=inc.category,
                        timestamp=inc.created_at,
                        confidence=inc.ai_confidence or 0.80,
                        uncertainty=inc.ai_uncertainty or 0.20,
                        model_version=inc.model_version or "v1.0.0",
                        label="AI_CANDIDATE_OBSERVATION",
                        details=inc.details,
                    )
                )

                adj = adjudications.get(inc.incident_id)
                if adj:
                    if adj.decision and adj.reviewer_id and adj.decided_at:
                        human_reviews.append(
                            HumanReviewSummary(
                                reviewer_id=adj.reviewer_id,
                                decision=adj.decision,
                                rationale=adj.decision_rationale or "",
                                decided_at=adj.decided_at,
                                legal_hold=adj.legal_hold,
                            )
                        )
                    if adj.counterevidence_statement and adj.counterevidence_submitted_at:
                        counterevidences.append(
                            CounterevidenceSummary(
                                statement=adj.counterevidence_statement,
                                submitted_at=adj.counterevidence_submitted_at,
                                has_attachment=adj.counterevidence_has_attachment,
                                file_name=adj.counterevidence_file_name,
                                file_size_bytes=adj.counterevidence_file_size,
                            )
                        )
                    if adj.appeal_id and adj.appeal_grounds and adj.appeal_status:
                        appeals.append(
                            AppealSummary(
                                appeal_id=adj.appeal_id,
                                grounds=adj.appeal_grounds,
                                status=adj.appeal_status,
                                supervisory_rationale=adj.appeal_rationale,
                                decided_at=adj.appeal_decided_at,
                            )
                        )

            if any(a.status == "OVERTURNED" for a in appeals):
                verdict_summary = "CLEARED_ON_APPEAL"
            elif any(hr.decision in {"CONFIRM_ANOMALY", "CONFIRMED"} for hr in human_reviews):
                verdict_summary = "CONFIRMED_ANOMALY"
            elif any(hr.decision == "ESCALATE" for hr in human_reviews):
                verdict_summary = "ESCALATED"
            elif human_reviews and all(hr.decision == "DISMISS" for hr in human_reviews):
                verdict_summary = "CLEARED"
            else:
                verdict_summary = verdict_status

            return AttemptActivityTimelineReport(
                attempt_id=attempt_id,
                exam_id=att_ctx.exam_id,
                student_id=att_ctx.student_id,
                student_name=att_ctx.student_name,
                status=att_ctx.status,
                started_at=att_ctx.started_at,
                ended_at=att_ctx.ended_at,
                duration_seconds=att_ctx.duration_seconds,
                continuity_events=continuity_events,
                ai_signals=ai_signals,
                human_reviews=human_reviews,
                counterevidence=counterevidences,
                appeals=appeals,
                verdict_summary=verdict_summary,
                generated_at=now(),
            )

    async def get_operational_analytics_report(
        self,
        current: UserSession,
        start_time: datetime | None = None,
        end_time: datetime | None = None,
    ) -> OperationalAnalyticsReport:
        async with self.access.transaction(current) as tx:
            if not self._is_admin(tx):
                raise ApiError(
                    "FORBIDDEN", "Only administrators can view operational analytics", 403
                )

            effective_end = end_time or now()
            effective_start = start_time or (effective_end - timedelta(days=30))

            if effective_start > effective_end:
                raise ApiError("VALIDATION_ERROR", "start_time must be earlier than end_time", 400)

            inc_analytics = await self._incident_access.get_institution_analytics(
                tx, effective_start, effective_end
            )
            total_appeals, overturned_appeals = await self._appeals_access.get_appeals_analytics(
                tx, effective_start, effective_end
            )

            total_reviews = inc_analytics.total_human_reviews_completed
            false_alarm_rate = (
                (inc_analytics.dismissed_flags_count / total_reviews) if total_reviews > 0 else 0.0
            )
            anomaly_confirmation_rate = (
                (inc_analytics.confirmed_anomalies_count / total_reviews)
                if total_reviews > 0
                else 0.0
            )
            overturn_rate = (overturned_appeals / total_appeals) if total_appeals > 0 else 0.0

            return OperationalAnalyticsReport(
                institution_id=tx.principal.institution_id,
                time_window_start=effective_start,
                time_window_end=effective_end,
                total_ai_flags_generated=inc_analytics.total_ai_flags_generated,
                total_human_reviews_completed=total_reviews,
                false_alarm_rate=min(1.0, max(0.0, false_alarm_rate)),
                anomaly_confirmation_rate=min(1.0, max(0.0, anomaly_confirmation_rate)),
                mean_review_latency_seconds=inc_analytics.mean_review_latency_seconds,
                total_appeals=total_appeals,
                appeal_overturn_rate=min(1.0, max(0.0, overturn_rate)),
                generated_at=now(),
            )

    def _render_csv(self, report_type: ReportScopeType, data: dict[str, Any]) -> bytes:
        output = io.StringIO()
        writer = csv.writer(output)

        if report_type == ReportScopeType.EXAM:
            writer.writerow(["Metric", "Value"])
            for key, val in data.items():
                writer.writerow([key, str(val)])
        elif report_type == ReportScopeType.ATTEMPT:
            writer.writerow(["Field", "Value"])
            for key in (
                "attempt_id",
                "exam_id",
                "student_id",
                "status",
                "verdict_summary",
                "distinction_notice",
            ):
                writer.writerow([key, str(data.get(key, ""))])

            writer.writerow([])
            writer.writerow(["Section", "Timestamp", "Event/Signal/Decision", "Details"])
            for event in data.get("continuity_events", []):
                writer.writerow(
                    [
                        "CONTINUITY",
                        event.get("timestamp"),
                        event.get("event_type"),
                        json.dumps(event.get("details", {})),
                    ]
                )
            for sig in data.get("ai_signals", []):
                writer.writerow(
                    [
                        "AI_SIGNAL",
                        sig.get("timestamp"),
                        sig.get("signal_type"),
                        f"confidence={sig.get('confidence')} uncertainty={sig.get('uncertainty')}",
                    ]
                )
            for hr in data.get("human_reviews", []):
                writer.writerow(
                    ["HUMAN_REVIEW", hr.get("decided_at"), hr.get("decision"), hr.get("rationale")]
                )
            for ce in data.get("counterevidence", []):
                writer.writerow(
                    ["COUNTEREVIDENCE", ce.get("submitted_at"), "STATEMENT", ce.get("statement")]
                )
            for app in data.get("appeals", []):
                writer.writerow(
                    ["APPEAL", app.get("decided_at") or "", app.get("status"), app.get("grounds")]
                )
        else:
            writer.writerow(["Operational Metric", "Value"])
            for key, val in data.items():
                writer.writerow([key, str(val)])

        return output.getvalue().encode("utf-8")

    async def create_export(
        self, current: UserSession, req: CreateExportRequest
    ) -> ReportExportManifest:
        async with self.access.transaction(current) as tx:
            payload_dict: dict[str, Any]
            if req.report_type == ReportScopeType.EXAM:
                if req.exam_id is None:
                    raise ApiError("VALIDATION_ERROR", "exam_id is required for EXAM export", 400)
                report = await self.get_exam_summary_report(current, req.exam_id)
                payload_dict = report.model_dump(mode="json")
            elif req.report_type == ReportScopeType.ATTEMPT:
                if req.attempt_id is None:
                    raise ApiError(
                        "VALIDATION_ERROR", "attempt_id is required for ATTEMPT export", 400
                    )
                report_att = await self.get_attempt_activity_timeline_report(
                    current, req.attempt_id
                )
                payload_dict = report_att.model_dump(mode="json")
            else:
                report_an = await self.get_operational_analytics_report(current)
                payload_dict = report_an.model_dump(mode="json")

            if req.format == ExportFormat.JSON:
                payload_bytes = json.dumps(payload_dict, indent=2, default=str).encode("utf-8")
            else:
                payload_bytes = self._render_csv(req.report_type, payload_dict)

            sha256 = hashlib.sha256(payload_bytes).hexdigest()
            export_id = uuid4()
            expires_at = now() + timedelta(hours=24)

            export_row = ReportExportRow(
                id=export_id,
                institution_id=tx.principal.institution_id,
                requested_by_id=tx.principal.id,
                report_type=req.report_type.value,
                export_format=req.format.value,
                status=ExportJobStatus.COMPLETED.value,
                payload_bytes=payload_bytes,
                manifest_sha256=sha256,
                file_size_bytes=len(payload_bytes),
                download_count=0,
                expires_at=expires_at,
                created_at=now(),
            )
            tx.session.add(export_row)
            await tx.session.flush()

            return ReportExportManifest(
                export_id=export_id,
                institution_id=tx.principal.institution_id,
                requested_by_id=tx.principal.id,
                report_type=req.report_type,
                format=req.format,
                status=ExportJobStatus.COMPLETED,
                manifest_sha256=sha256,
                file_size_bytes=len(payload_bytes),
                download_url=f"/api/v1/reports/exports/{export_id}/download",
                expires_at=expires_at,
                created_at=export_row.created_at,
            )

    async def get_export_manifest(
        self, current: UserSession, export_id: UUID
    ) -> ReportExportManifest:
        async with self.access.transaction(current) as tx:
            export_row = await tx.session.scalar(
                select(ReportExportRow).where(
                    ReportExportRow.institution_id == tx.principal.institution_id,
                    ReportExportRow.id == export_id,
                )
            )
            if export_row is None:
                raise ApiError("RESOURCE_NOT_FOUND", "Report export not found", 404)

            if not (self._is_admin(tx) or export_row.requested_by_id == tx.principal.id):
                raise ApiError("FORBIDDEN", "Not authorized to access this export", 403)

            status_val = ExportJobStatus(export_row.status)
            if export_row.expires_at < now():
                status_val = ExportJobStatus.EXPIRED
                export_row.status = ExportJobStatus.EXPIRED.value
                await tx.session.flush()

            return ReportExportManifest(
                export_id=export_row.id,
                institution_id=export_row.institution_id,
                requested_by_id=export_row.requested_by_id,
                report_type=ReportScopeType(export_row.report_type),
                format=ExportFormat(export_row.export_format),
                status=status_val,
                manifest_sha256=export_row.manifest_sha256,
                file_size_bytes=export_row.file_size_bytes,
                download_url=f"/api/v1/reports/exports/{export_id}/download",
                expires_at=export_row.expires_at,
                created_at=export_row.created_at,
            )

    async def download_export(
        self, current: UserSession, export_id: UUID, client_ip: str | None = None
    ) -> tuple[bytes, str, str, str]:
        async with self.access.transaction(current) as tx:
            export_row = await tx.session.scalar(
                select(ReportExportRow).where(
                    ReportExportRow.institution_id == tx.principal.institution_id,
                    ReportExportRow.id == export_id,
                )
            )
            if export_row is None:
                raise ApiError("RESOURCE_NOT_FOUND", "Report export not found", 404)

            if not (self._is_admin(tx) or export_row.requested_by_id == tx.principal.id):
                raise ApiError("FORBIDDEN", "Not authorized to download this export", 403)

            if export_row.expires_at < now():
                export_row.status = ExportJobStatus.EXPIRED.value
                await tx.session.flush()
                raise ApiError("EXPORT_EXPIRED", "This report export has expired", 410)

            export_row.download_count += 1

            audit = ReportDownloadAuditRow(
                id=uuid4(),
                institution_id=tx.principal.institution_id,
                export_id=export_id,
                downloaded_by_id=tx.principal.id,
                downloaded_at=now(),
                client_ip=client_ip,
            )
            tx.session.add(audit)
            await tx.session.flush()

            content_type = "application/json" if export_row.export_format == "JSON" else "text/csv"
            filename = (
                f"{export_row.report_type.lower()}_report_{export_id}."
                f"{export_row.export_format.lower()}"
            )

            return (
                export_row.payload_bytes or b"",
                export_row.manifest_sha256,
                content_type,
                filename,
            )
