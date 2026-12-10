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

                # Actual distinct incidents across all associated sessions (InvigilatorAlertRow + DemoStudentSessionEventRow)
                from neuroproctor.modules.alerts.models import InvigilatorAlertRow
                gs_alerts = session.scalars(
                    select(InvigilatorAlertRow).where(InvigilatorAlertRow.group_session_id.in_(gs_ids))
                ).all()
                ai_events = session.scalars(
                    select(DemoStudentSessionEventRow).where(
                        DemoStudentSessionEventRow.group_session_id.in_(gs_ids)
                    )
                ).all()
                ai_flags_count = len(gs_alerts) + len(ai_events)
                verified_anomalies_count = sum(
                    1 for a in gs_alerts if (a.status or "").upper() in ("RESOLVED", "CONFIRMED")
                ) + sum(
                    1 for e in ai_events
                    if (e.severity or "").upper() in ("CRITICAL", "HIGH")
                    and not any(k in (e.category or "").upper() for k in ("WRITING", "DESK", "CAMERA", "DROPOUT"))
                )
                dismissed_flags_count = sum(
                    1 for a in gs_alerts if (a.status or "").upper() in ("DISMISSED", "FALSE_POSITIVE")
                ) + sum(
                    1 for e in ai_events
                    if (e.severity or "").upper() in ("LOW", "INFO")
                    or any(k in (e.category or "").upper() for k in ("WRITING", "DESK", "CAMERA", "DROPOUT"))
                )
                pending_review_count = sum(
                    1 for a in gs_alerts if (a.status or "").upper() in ("NEW", "UNACKNOWLEDGED", "ACKNOWLEDGED", "UNDER_REVIEW", "PENDING")
                ) + sum(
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

            # Role scoping: Invigilators view only their assigned sessions (canonical credential + invigilator UUID resolution)
            if current.role and current.role.lower() == "invigilator":
                from neuroproctor.common.rbac import resolve_invigilator_identity_ids

                inst_for_scope = current.institution_id or UUID("00000000-0000-0000-0000-000000000001")
                target_ids = resolve_invigilator_identity_ids(
                    session,
                    institution_id=inst_for_scope,
                    user_id=current.subject,
                    user_email=current.email,
                )
                invig_name = current.display_name or ""
                if target_ids:
                    stmt = stmt.where(
                        (DemoGroupSessionRow.primary_invigilator_id.in_(target_ids))
                        | (DemoGroupSessionRow.primary_invigilator_name == invig_name)
                    )
                else:
                    stmt = stmt.where(DemoGroupSessionRow.primary_invigilator_name == invig_name)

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
        """Unified authoritative examination report unifying alerts, telemetry, attendance, and roster."""
        from neuroproctor.common.rbac import resolve_invigilator_identity_ids
        from neuroproctor.modules.alerts.models import AlertEvidenceRow, InvigilatorAlertRow
        from neuroproctor.modules.demo_university.models import (
            DemoGroupSessionRow,
            DemoSessionParticipantRow,
            DemoStudentRow,
            DemoStudentSessionEventRow,
            ExamSessionAttendanceRow,
            SessionLifecycleEventRow,
            SessionTelemetryMetricsRow,
            _to_utc,
        )
        from neuroproctor.modules.demo_university.persistence import DatabaseManager

        db = DatabaseManager.get_instance()
        try:
            SessionTelemetryMetricsRow.__table__.create(bind=db.engine, checkfirst=True)
        except Exception:
            pass

        with db.session_scope() as session:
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
                target_ids = resolve_invigilator_identity_ids(
                    session,
                    institution_id=session_row.institution_id,
                    user_id=current.subject,
                    user_email=current.email,
                )
                invig_name = (current.display_name or "").strip()
                is_assigned = (
                    (session_row.primary_invigilator_id in target_ids)
                    or (bool(invig_name) and session_row.primary_invigilator_name == invig_name)
                )
                if not is_assigned:
                    raise ApiError("FORBIDDEN", "Not authorized to view this session report", 403)

            # 3. Query ALL persisted AI telemetry & alert sources for this session
            participants = session.scalars(
                select(DemoSessionParticipantRow)
                .where(DemoSessionParticipantRow.group_session_id == session_row.id)
                .order_by(DemoSessionParticipantRow.student_number)
            ).all()

            att_rows = session.scalars(
                select(ExamSessionAttendanceRow).where(ExamSessionAttendanceRow.session_id == session_row.id)
            ).all()
            att_map = {att.student_id: att for att in att_rows}

            alert_rows = session.scalars(
                select(InvigilatorAlertRow)
                .where(InvigilatorAlertRow.group_session_id == session_row.id)
                .order_by(InvigilatorAlertRow.created_at)
            ).all()
            events = session.scalars(
                select(DemoStudentSessionEventRow)
                .where(DemoStudentSessionEventRow.group_session_id == session_row.id)
                .order_by(DemoStudentSessionEventRow.timestamp_offset_seconds)
            ).all()
            telem_row = session.scalar(
                select(SessionTelemetryMetricsRow).where(
                    SessionTelemetryMetricsRow.group_session_id == session_row.id
                )
            )

            # Include unflushed live deltas only while session is active LIVE
            pending_telem: dict[str, int] = {}
            if (session_row.status or "").upper() in ("LIVE", "IN_PROGRESS"):
                try:
                    from neuroproctor.modules.ai_orchestrator.telemetry_tracker import SessionTelemetryTracker

                    tracker = SessionTelemetryTracker.get_instance()
                    with tracker._lock:
                        pending_telem = dict(tracker._pending.get(session_row.id, {}))
                except Exception:
                    pending_telem = {}

            # Evidence reference lookup (bounded/safe metadata ref)
            alert_ids = [a.id for a in alert_rows]
            ev_ref_map: dict[UUID, str] = {}
            if alert_ids:
                try:
                    ev_recs = session.scalars(
                        select(AlertEvidenceRow).where(AlertEvidenceRow.alert_id.in_(alert_ids))
                    ).all()
                    for er in ev_recs:
                        if er.alert_id not in ev_ref_map:
                            ev_ref_map[er.alert_id] = er.storage_ref or f"EVD-{str(er.id)[:8].upper()}"
                except Exception:
                    pass

            # Student lookup across participants + DemoStudentRow
            stu_by_id: dict[UUID, tuple[str, str]] = {
                p.student_id: (p.student_name, p.student_number) for p in participants
            }
            part_by_id = {p.id: p for p in participants}
            missing_stu_ids = {
                a.student_id for a in alert_rows if a.student_id and a.student_id not in stu_by_id
            } | {
                e.student_id for e in events if e.student_id and e.student_id not in stu_by_id
            }
            if missing_stu_ids:
                for st in session.scalars(select(DemoStudentRow).where(DemoStudentRow.id.in_(missing_stu_ids))).all():
                    stu_by_id[st.id] = (st.full_name, st.student_number)

            # Reference start time for accurate UTC-safe timecodes
            ref_start_dt = _to_utc(session_row.actual_start) or _to_utc(session_row.scheduled_start) or _to_utc(session_row.created_at)

            def _fmt_timecode(offset_secs: int | None) -> str:
                if offset_secs is None or offset_secs < 0:
                    return "00:00"
                mins = int(offset_secs // 60)
                secs = int(offset_secs % 60)
                return f"{mins:02d}:{secs:02d}"

            def _calc_offset(dt_val: datetime | None) -> int:
                dt_utc = _to_utc(dt_val)
                if dt_utc is None or ref_start_dt is None:
                    return 0
                return max(0, int((dt_utc - ref_start_dt).total_seconds()))

            def _map_alert_review_status(al: InvigilatorAlertRow) -> str:
                st = (al.status or "NEW").upper()
                cat_u = (al.alert_type or "").upper()
                if "WRITING" in cat_u or "DESK" in cat_u:
                    return "DISMISSED"
                if "CAMERA" in cat_u or "DROPOUT" in cat_u:
                    return "OPERATIONAL_GAP"
                if st in ("RESOLVED", "CONFIRMED"):
                    return "CONFIRMED"
                if st in ("DISMISSED", "FALSE_POSITIVE"):
                    return "DISMISSED"
                if st == "UNDER_REVIEW":
                    return "UNDER_REVIEW"
                return "PENDING_REVIEW"

            # 4. Group consecutive alert frame rows (<=20s gap, same type, student, & review state) into distinct observation episodes
            incident_items: list[IncidentReportItem] = []
            clusters: list[dict[str, Any]] = []
            for al in alert_rows:
                rev_st = _map_alert_review_status(al)
                al_type_u = (al.alert_type or "SUSPICIOUS_OBSERVATION").upper()
                al_ts = _to_utc(al.last_occurred_at) or _to_utc(al.created_at)
                occ = max(1, int(al.occurrence_count or 1))

                matched_cluster = None
                for cl in reversed(clusters):
                    if (
                        cl["alert_type"] == al_type_u
                        and cl["student_id"] == al.student_id
                        and cl["review_status"] == rev_st
                    ):
                        prev_ts = cl["last_ts"]
                        if al_ts and prev_ts and abs((al_ts - prev_ts).total_seconds()) <= 20.0:
                            matched_cluster = cl
                        break

                if matched_cluster is not None:
                    matched_cluster["occ_total"] += occ
                    matched_cluster["last_ts"] = al_ts or matched_cluster["last_ts"]
                    if al.confidence is not None:
                        matched_cluster["max_conf"] = max(matched_cluster["max_conf"], float(al.confidence))
                    if (al.severity or "").upper() == "CRITICAL":
                        matched_cluster["severity"] = "CRITICAL"
                    elif (al.severity or "").upper() == "HIGH" and matched_cluster["severity"] not in ("CRITICAL",):
                        matched_cluster["severity"] = "HIGH"
                else:
                    clusters.append(
                        {
                            "lead": al,
                            "alert_type": al_type_u,
                            "student_id": al.student_id,
                            "review_status": rev_st,
                            "severity": (al.severity or "HIGH").upper(),
                            "occ_total": occ,
                            "first_ts": _to_utc(al.created_at) or al_ts,
                            "last_ts": al_ts or _to_utc(al.created_at),
                            "max_conf": float(al.confidence if al.confidence is not None else 0.85),
                        }
                    )

            for cl in clusters:
                lead: InvigilatorAlertRow = cl["lead"]
                first_off = _calc_offset(cl["first_ts"])
                last_off = _calc_offset(cl["last_ts"])
                first_tc = _fmt_timecode(first_off)
                last_tc = _fmt_timecode(last_off)
                stu_pair = stu_by_id.get(lead.student_id) if lead.student_id else None
                occ_cnt = cl["occ_total"]
                base_desc = lead.message or lead.title or "AI observation flagged for review."
                if occ_cnt > 1:
                    base_desc = f"{base_desc} (Grouped {occ_cnt} frame detections across {first_tc}–{last_tc})"

                decision_txt = None
                notes_txt = lead.resolution_notes or lead.dismissal_reason
                if cl["review_status"] == "CONFIRMED":
                    decision_txt = "Confirmed Anomaly"
                elif cl["review_status"] == "DISMISSED":
                    decision_txt = "Dismissed / False Positive"
                elif cl["review_status"] == "UNDER_REVIEW":
                    decision_txt = "Under Invigilator Review"
                elif cl["review_status"] == "PENDING_REVIEW":
                    decision_txt = "Pending Human Review"

                payload_dict = lead.payload if isinstance(lead.payload, dict) else {}
                signals_dict = payload_dict.get("signals") if isinstance(payload_dict.get("signals"), dict) else {}
                cam_src = str(signals_dict.get("camera_source") or "Exam Surveillance Camera")
                ev_ref = ev_ref_map.get(lead.id) or f"ALT-{str(lead.id)[:8].upper()}"

                incident_items.append(
                    IncidentReportItem(
                        id=lead.id,
                        event_code=str(lead.id)[:8].upper(),
                        category=cl["alert_type"],
                        severity=cl["severity"],
                        confidence=round(cl["max_conf"], 3),
                        wall_clock_time=cl["first_ts"],
                        timestamp_offset_seconds=first_off,
                        timecode=first_tc,
                        first_seen_timecode=first_tc,
                        last_seen_timecode=last_tc,
                        occurrence_count=occ_cnt,
                        description=base_desc,
                        evidence_frame_url=None,
                        evidence_reference=ev_ref,
                        student_name=stu_pair[0] if stu_pair else None,
                        student_number=stu_pair[1] if stu_pair else None,
                        review_status=cl["review_status"],
                        reviewer_decision=decision_txt,
                        resolution_notes=notes_txt,
                        source=lead.source or "AI",
                        camera_source=cam_src,
                    )
                )

            for ev in events:
                part = part_by_id.get(ev.participant_id) if ev.participant_id else None
                stu_pair = (part.student_name, part.student_number) if part else (stu_by_id.get(ev.student_id) if ev.student_id else None)
                cat_upper = (ev.category or "").upper()
                sev_upper = (ev.severity or "MEDIUM").upper()
                is_writing = "WRITING" in cat_upper or "DESK" in cat_upper
                is_camera = "CAMERA" in cat_upper or "DROPOUT" in cat_upper

                if is_writing:
                    rev_status = "DISMISSED"
                elif is_camera:
                    rev_status = "OPERATIONAL_GAP"
                else:
                    rev_status = "PENDING_REVIEW"

                off_secs = int(ev.timestamp_offset_seconds or 0)
                tc = _fmt_timecode(off_secs)
                incident_items.append(
                    IncidentReportItem(
                        id=ev.id,
                        event_code=ev.event_code,
                        category=cat_upper,
                        severity=sev_upper,
                        confidence=round(ev.confidence, 3) if ev.confidence is not None else 1.0,
                        wall_clock_time=_to_utc(ev.wall_clock_time),
                        timestamp_offset_seconds=off_secs,
                        timecode=tc,
                        first_seen_timecode=tc,
                        last_seen_timecode=tc,
                        occurrence_count=1,
                        description=ev.description,
                        evidence_frame_url=ev.evidence_frame_url,
                        evidence_reference=ev.event_code,
                        student_name=stu_pair[0] if stu_pair else None,
                        student_number=stu_pair[1] if stu_pair else None,
                        review_status=rev_status,
                        reviewer_decision="Pending Human Review" if rev_status == "PENDING_REVIEW" else rev_status,
                        resolution_notes=None,
                        source="AI",
                        camera_source="Candidate Workstation Cam 1",
                    )
                )

            incident_items.sort(key=lambda item: (item.timestamp_offset_seconds, item.event_code))

            # 5. Reconcile Candidate Attendance, Identity Verification & Alert Counts strictly separately (Part 4)
            present_count = 0
            absent_count = 0
            pending_att_count = 0
            review_required_count = 0

            verified_count = 0
            unverified_count = 0
            mismatch_count = 0
            absent_not_verified_count = 0
            candidates_with_alerts_count = 0

            candidate_items: list[CandidateReportItem] = []
            for p in participants:
                att_rec = att_map.get(p.student_id)
                att_status = (att_rec.attendance_status if att_rec else (p.attendance_status or "NOT_STARTED")).upper()
                ver_method = att_rec.verification_method if att_rec else None
                first_ver_at = (
                    _to_utc(att_rec.first_verified_at)
                    if (att_rec and att_rec.first_verified_at)
                    else _to_utc(p.join_time)
                )

                # Candidate's grouped incidents & raw alert counts
                cand_incidents = [
                    it for it in incident_items
                    if (it.student_number and it.student_number == p.student_number)
                    or (it.student_name and it.student_name == p.student_name)
                ]
                cand_total_events = len(cand_incidents)
                cand_confirmed = sum(1 for it in cand_incidents if it.review_status == "CONFIRMED")
                cand_pending = sum(1 for it in cand_incidents if it.review_status in ("PENDING_REVIEW", "UNDER_REVIEW"))
                cand_dismissed = sum(1 for it in cand_incidents if it.review_status == "DISMISSED")
                cand_crit = sum(
                    1 for it in cand_incidents
                    if it.review_status != "DISMISSED" and it.severity in ("CRITICAL", "HIGH")
                )
                has_active_mismatch = (
                    ver_method == "IDENTITY_CONFLICT_DETECTED"
                    or any(
                        "MISMATCH" in it.category and it.review_status != "DISMISSED" and att_status != "PRESENT"
                        for it in cand_incidents
                    )
                )

                if cand_total_events > 0:
                    candidates_with_alerts_count += 1

                # Disjoint Attendance Counter
                if att_status in ("PRESENT", "ATTENDED"):
                    present_count += 1
                elif att_status == "ABSENT":
                    absent_count += 1
                elif att_status == "REVIEW_REQUIRED":
                    review_required_count += 1
                else:
                    pending_att_count += 1

                # Disjoint Identity Verification Partition (sums strictly to registered_count)
                if att_status in ("ABSENT", "NOT_APPLICABLE"):
                    id_ver_status = "ABSENT_NOT_APPLICABLE"
                    absent_not_verified_count += 1
                elif has_active_mismatch:
                    id_ver_status = "MISMATCH_CONFLICT"
                    mismatch_count += 1
                elif att_status in ("PRESENT", "ATTENDED"):
                    id_ver_status = "VERIFIED"
                    verified_count += 1
                elif att_status == "REVIEW_REQUIRED":
                    id_ver_status = "REVIEW_REQUIRED"
                    unverified_count += 1
                else:
                    id_ver_status = "PENDING_UNVERIFIED"
                    unverified_count += 1

                # Monitoring & Review status strictly consistent with Attendance + Incidents
                if session_row.status.upper() == "SCHEDULED":
                    mon_status = "PRE_EXAM"
                    cand_rev_status = "PRE_EXAM"
                elif session_row.status.upper() in ("CANCELLED", "CANCELED") and not cand_incidents:
                    mon_status = "CANCELED"
                    cand_rev_status = "NOT_APPLICABLE"
                elif att_status == "ABSENT":
                    mon_status = "ABSENT"
                    cand_rev_status = "PENDING_REVIEW" if cand_pending > 0 else "ABSENT_NO_MONITORING"
                elif cand_confirmed > 0:
                    mon_status = "CONFIRMED_ANOMALIES"
                    cand_rev_status = "CONFIRMED_INCIDENT"
                elif cand_pending > 0 or att_status == "REVIEW_REQUIRED":
                    mon_status = "UNDER_REVIEW"
                    cand_rev_status = "PENDING_REVIEW"
                elif att_status in ("PRESENT", "ATTENDED"):
                    mon_status = "VERIFIED_CLEAR"
                    cand_rev_status = "CLEAR"
                else:
                    mon_status = "PENDING"
                    cand_rev_status = "PENDING"

                has_comp = (
                    session_row.status.upper() in ("LIVE", "COMPLETED")
                    and att_status not in ("ABSENT", "NOT_STARTED", "PENDING_VERIFICATION", "NOT_APPLICABLE")
                )
                penalty = (0.15 * cand_confirmed) + (0.05 * cand_pending)
                comp_score = round(max(0.0, min(1.0, 1.0 - penalty)), 2) if has_comp else 0.0

                candidate_items.append(
                    CandidateReportItem(
                        student_id=p.student_id,
                        student_name=p.student_name,
                        student_number=p.student_number,
                        attendance_status=att_status,
                        identity_verification_status=id_ver_status,
                        individual_monitoring_status=mon_status,
                        review_status=cand_rev_status,
                        compliance_score=comp_score,
                        has_compliance_score=has_comp,
                        total_events=cand_total_events,
                        critical_events=cand_crit,
                        pending_events=cand_pending,
                        confirmed_events=cand_confirmed,
                        dismissed_events=cand_dismissed,
                        verification_method=ver_method,
                        first_verified_at=first_ver_at,
                    )
                )

            registered_count = len(participants)
            unique_observed_count = present_count + review_required_count

            # 6. Build Exhaustive 12-Metric AI Monitoring Breakdown (Part 2)
            t_frames = (telem_row.total_frames_processed if telem_row else 0) + pending_telem.get("total_frames_processed", 0)
            t_raw = (telem_row.raw_frame_detections_count if telem_row else 0) + pending_telem.get("raw_frame_detections_count", 0)
            t_phone_frames = (telem_row.phone_frame_detections_count if telem_row else 0) + pending_telem.get("phone_frame_detections_count", 0)
            t_gaze_frames = (telem_row.gaze_deviation_frames_count if telem_row else 0) + pending_telem.get("gaze_deviation_frames_count", 0)
            t_head_frames = (telem_row.head_pose_deviation_frames_count if telem_row else 0) + pending_telem.get("head_pose_deviation_frames_count", 0)
            t_writing_frames = (telem_row.writing_at_desk_frames_count if telem_row else 0) + pending_telem.get("writing_at_desk_frames_count", 0)
            t_dropout_frames = (telem_row.camera_dropout_count if telem_row else 0) + pending_telem.get("camera_dropout_count", 0)

            alert_raw_total = sum(it.occurrence_count for it in incident_items)
            raw_frame_detections_count = max(t_raw, alert_raw_total)
            distinct_observation_events_count = len(incident_items)

            phone_items = [it for it in incident_items if "PHONE" in it.category]
            gaze_items = [it for it in incident_items if any(k in it.category for k in ("GAZE", "LOOKING_LEFT", "LOOKING_RIGHT", "LOOK_AWAY"))]
            head_items = [it for it in incident_items if "HEAD" in it.category]
            writing_items = [it for it in incident_items if "WRITING" in it.category or "DESK" in it.category]
            dropout_items = [it for it in incident_items if "CAMERA" in it.category or "DROPOUT" in it.category]

            phone_observations_count = max(t_phone_frames, sum(it.occurrence_count for it in phone_items))
            distinct_phone_events_count = len(phone_items)
            unique_phone_candidates = {
                it.student_number or it.student_name
                for it in phone_items
                if (it.student_number or it.student_name)
            }
            distinct_phone_incidents_count = len(unique_phone_candidates)

            gaze_deviations_count = max(t_gaze_frames, sum(it.occurrence_count for it in gaze_items))
            sustained_gaze_diversions_count = len(gaze_items)
            head_pose_deviations_count = max(t_head_frames, sum(it.occurrence_count for it in head_items))
            writing_at_desk_observations_count = max(t_writing_frames, sum(it.occurrence_count for it in writing_items))
            camera_dropout_count = max(t_dropout_frames, sum(it.occurrence_count for it in dropout_items))

            confirmed_incidents_count = sum(1 for it in incident_items if it.review_status == "CONFIRMED")
            pending_review_events_count = sum(1 for it in incident_items if it.review_status in ("PENDING_REVIEW", "UNDER_REVIEW"))
            dismissed_events_count = sum(1 for it in incident_items if it.review_status == "DISMISSED")

            def _sev_bucket(rev_filter: tuple[str, ...] | None = None) -> dict[str, int]:
                pool = incident_items if rev_filter is None else [it for it in incident_items if it.review_status in rev_filter]
                return {
                    "CRITICAL": sum(1 for it in pool if it.severity == "CRITICAL"),
                    "HIGH": sum(1 for it in pool if it.severity == "HIGH"),
                    "MEDIUM": sum(1 for it in pool if it.severity == "MEDIUM"),
                    "LOW": sum(1 for it in pool if it.severity in ("LOW", "INFO")),
                }

            sev_all = _sev_bucket(None)
            by_severity_full: dict[str, Any] = {
                **sev_all,
                "confirmed": _sev_bucket(("CONFIRMED",)),
                "pending": _sev_bucket(("PENDING_REVIEW", "UNDER_REVIEW")),
                "dismissed": _sev_bucket(("DISMISSED",)),
            }

            ai_monitoring_summary = {
                "total_frames_processed": max(t_frames, raw_frame_detections_count),
                "raw_frame_detections_count": raw_frame_detections_count,
                "distinct_observation_events_count": distinct_observation_events_count,
                "confirmed_incidents_count": confirmed_incidents_count,
                "pending_review_events_count": pending_review_events_count,
                "dismissed_events_count": dismissed_events_count,
                "phone_observations_count": phone_observations_count,
                "distinct_phone_events_count": distinct_phone_events_count,
                "distinct_phone_incidents_count": distinct_phone_incidents_count,
                "gaze_deviations_count": gaze_deviations_count,
                "sustained_gaze_diversions_count": sustained_gaze_diversions_count,
                "head_pose_deviations_count": head_pose_deviations_count,
                "writing_at_desk_observations_count": writing_at_desk_observations_count,
                "camera_dropout_count": camera_dropout_count,
                "by_severity": by_severity_full,
                "attendance_summary": {
                    "total_registered": registered_count,
                    "present_count": present_count,
                    "absent_count": absent_count,
                    "pending_count": pending_att_count,
                    "review_required_count": review_required_count,
                    "attendance_percentage": round((present_count / registered_count * 100.0), 1)
                    if registered_count > 0 and session_row.status.upper() in ("LIVE", "COMPLETED")
                    else 0.0,
                },
            }

            # 7. Lifecycle History (Requirement 8)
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
                        timestamp=_to_utc(lcr.created_at),
                        actor=actor_str,
                        reason=reason_str,
                        description=desc,
                    )
                )

            if not lifecycle_history:
                lifecycle_history.append(
                    LifecycleHistoryItem(
                        event_type="SESSION_CREATED",
                        timestamp=_to_utc(session_row.created_at),
                        actor="Administrator",
                        reason="Standard examination scheduling",
                        description=f"Session created with initial code {session_row.session_code}",
                    )
                )

            # 8. Status-Specific Messaging & Truthful Evidence Conclusion (Part 5 Section I)
            status_upper = session_row.status.upper()
            duty_upper = session_row.assignment_status.upper()

            elapsed_mins: int | None = None
            if status_upper == "LIVE" and session_row.actual_start:
                start_dt = _to_utc(session_row.actual_start)
                if start_dt:
                    elapsed_mins = max(1, int((now() - start_dt).total_seconds() // 60))

            canceled_before = False
            if status_upper in ("CANCELLED", "CANCELED"):
                canceled_before = (session_row.actual_start is None and distinct_observation_events_count == 0)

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

            if status_upper == "SCHEDULED":
                evidence_conclusion = (
                    "This sitting has not commenced. No biometric identity checks, frame surveillance detections, "
                    "or reviewable anomalies exist yet."
                )
            elif status_upper in ("CANCELLED", "CANCELED") and canceled_before:
                evidence_conclusion = (
                    "This examination sitting was canceled prior to active monitoring. No surveillance telemetry "
                    "was captured and attendance requirements are marked not applicable."
                )
            else:
                evidence_conclusion = (
                    f"Automated AI surveillance recorded {raw_frame_detections_count} raw frame detection(s) "
                    f"consolidated into {distinct_observation_events_count} distinct observation event(s) "
                    f"(including {phone_observations_count} phone frame detection(s) across {distinct_phone_events_count} grouped event(s)). "
                    f"Human invigilator adjudication status: {confirmed_incidents_count} confirmed incident(s), "
                    f"{pending_review_events_count} event(s) pending human review, and {dismissed_events_count} dismissed/false-positive event(s). "
                    "Pending AI detections remain advisory until explicitly adjudicated by authorized examination staff."
                )

            reconciliation_notes = (
                f"Roster partition ({registered_count} registered): {verified_count} Identity Verified, "
                f"{mismatch_count} Mismatch/Conflict, {unverified_count} Pending/Unverified, "
                f"{absent_not_verified_count} Absent (Not Verified). Overlapping flag: {candidates_with_alerts_count} candidate(s) have associated alert events."
            )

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
                assigned_at=_to_utc(session_row.assigned_at),
                responded_at=_to_utc(session_row.responded_at),
                decline_reason=session_row.decline_reason,
                created_at=_to_utc(session_row.created_at),
                updated_at=_to_utc(last_update),
                scheduled_start=_to_utc(session_row.scheduled_start),
                scheduled_end=_to_utc(session_row.scheduled_end),
                actual_start=_to_utc(session_row.actual_start),
                actual_end=_to_utc(session_row.actual_end),
                duration_minutes=session_row.duration_minutes,
                elapsed_duration_minutes=elapsed_mins,
                cancellation_reason=session_row.cancellation_reason,
                canceled_at=_to_utc(session_row.canceled_at),
                canceled_by=str(session_row.canceled_by) if session_row.canceled_by else None,
                canceled_before_monitoring=canceled_before,
                registered_candidates_count=registered_count,
                unique_observed_candidates_count=unique_observed_count,
                identity_verification={
                    "verified_count": verified_count,
                    "unverified_count": unverified_count,
                    "mismatch_count": mismatch_count,
                    "absent_not_verified_count": absent_not_verified_count,
                    "candidates_with_alerts_count": candidates_with_alerts_count,
                },
                ai_monitoring=ai_monitoring_summary,
                candidates=candidate_items,
                incidents=incident_items,
                lifecycle_history=lifecycle_history,
                evidence_conclusion=evidence_conclusion,
                telemetry_reconciliation_notes=reconciliation_notes,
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
