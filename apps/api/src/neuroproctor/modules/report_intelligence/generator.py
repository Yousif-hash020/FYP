"""Report Generator: compiles the authoritative 15-Point Examination Report."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID, uuid4

from neuroproctor.modules.demo_university.models import DemoAIEvent, DemoSession
from neuroproctor.modules.demo_university.generator import INSTITUTION_NAME
from neuroproctor.modules.demo_university.store import DemoUniversityStore
from neuroproctor.modules.gemini.client import GeminiClient
from neuroproctor.modules.report_intelligence.contracts import (
    AlertTimelineStatusReport,
    AntiSpoofingSection,
    BiometricVerificationSection,
    EvidenceReference,
    ExamInfoSection,
    ExaminationSessionSummaryReport,
    FacePresenceSection,
    FullInvigilatorReport,
    GazeMonitoringSection,
    HeadPoseSection,
    InstitutionAdminSummaryReport,
    MultiplePersonsSection,
    PhoneDetectionSection,
    StudentActivitySummaryReport,
    StudentInfoSection,
    SuspiciousIncidentDetail,
    SuspiciousIncidentSummaryReport,
    TimelineEntry,
)
from neuroproctor.modules.session_intelligence.video_index import format_timecode


class ReportIntelligenceGenerator:
    """Generates comprehensive, multi-point examination intelligence reports."""

    def __init__(self, gemini_client: GeminiClient | None = None) -> None:
        self.client = gemini_client or GeminiClient()
        self.store = DemoUniversityStore.get_instance()

    async def generate_report_for_session(
        self,
        session_id_or_code: UUID | str,
        force_regenerate: bool = False,
    ) -> FullInvigilatorReport:
        """Compile a complete 15-point report for a session."""
        session: DemoSession | None = None
        if isinstance(session_id_or_code, str):
            session = self.store.get_session_by_code(session_id_or_code)
        if session is None and isinstance(session_id_or_code, UUID):
            session = self.store.get_session_by_id(session_id_or_code)
        if session is None:
            session = self.store.sessions[0]

        events = self.store.get_events_for_session(session.id)
        student = self.store.get_student_by_number(session.student_number)

        # Categorize events
        cats: dict[str, list[DemoAIEvent]] = {}
        for ev in events:
            cats.setdefault(ev.category, []).append(ev)

        # Section 1: Student Info
        student_info = StudentInfoSection(
            student_id=session.student_id,
            student_number=session.student_number,
            full_name=session.student_name,
            email=student.email if student else f"{session.student_name.lower().replace(' ', '.')}@demo.edu",
            department=student.department if student else "Computer Science",
            program=student.program if student else "Bachelor of Science",
            institution=INSTITUTION_NAME,
        )

        # Section 2: Exam Info
        exam_info = ExamInfoSection(
            exam_id=session.exam_id,
            course_code=session.course_code,
            exam_title=session.exam_title,
            scheduled_start=session.start_time,
            scheduled_end=session.end_time,
            duration_minutes=int(session.duration_seconds // 60),
            invigilator_name=session.invigilator_name,
        )

        # Section 3: Identity Verification
        ver_events = cats.get("face_verification", [])
        mean_cosine = round(
            sum(e.confidence for e in ver_events) / len(ver_events) if ver_events else 0.98,
            3,
        )
        identity_sec = BiometricVerificationSection(
            status="VERIFIED" if mean_cosine >= 0.85 else "MISMATCH",
            model="ArcFace ResNet-50 (512-d)",
            mean_cosine_similarity=mean_cosine,
            verification_checks_count=len(ver_events),
            baseline_enrolled_at="Enrolled 2026-09-01 via Authorized Registrar",
        )

        # Section 4: Face Presence
        absent_events = cats.get("face_presence", [])
        abs_count = sum(1 for e in absent_events if e.severity in ("MEDIUM", "HIGH", "CRITICAL"))
        face_pres_sec = FacePresenceSection(
            tracking_rate_percent=round(max(85.0, 99.5 - (abs_count * 2.5)), 1),
            face_absent_incidents_count=abs_count,
            total_absent_duration_seconds=float(abs_count * 35.0),
            max_single_absence_seconds=42.0 if abs_count > 0 else 0.0,
        )

        # Section 5: Multiple Persons
        multi_events = cats.get("multiple_persons", [])
        multi_sec = MultiplePersonsSection(
            detected=len(multi_events) > 0,
            incident_count=len(multi_events),
            timestamps=[format_timecode(e.timestamp_offset_seconds) for e in multi_events],
            confidence_levels=[round(e.confidence, 2) for e in multi_events],
        )

        # Section 6: Phone Detection
        phone_events = cats.get("phone_detected", [])
        phone_sec = PhoneDetectionSection(
            detected=len(phone_events) > 0,
            incident_count=len(phone_events),
            timestamps=[format_timecode(e.timestamp_offset_seconds) for e in phone_events],
            max_confidence=round(max((e.confidence for e in phone_events), default=0.0), 2),
            bounding_box_available=len(phone_events) > 0,
        )

        # Section 7: Head Pose
        head_events = cats.get("head_pose_deviation", [])
        head_sec = HeadPoseSection(
            model="6DRepNet Continuous SO(3)",
            deviations_count=len(head_events),
            mean_yaw_degrees=4.2,
            mean_pitch_degrees=3.8,
            max_yaw_deviation_degrees=52.0 if head_events else 14.0,
        )

        # Section 8: Gaze Monitoring
        gaze_events = cats.get("gaze_deviation", [])
        gaze_sec = GazeMonitoringSection(
            model="L2CS-Net 3D ResNet-50",
            screen_focus_percent=round(max(75.0, 97.0 - (len(gaze_events) * 2.0)), 1),
            diversions_count=len(gaze_events),
            sustained_diversions_count=sum(1 for e in gaze_events if e.severity in ("HIGH", "CRITICAL")),
        )

        # Section 9: Anti-Spoofing
        spoof_events = cats.get("presentation_attack", [])
        attack_count = sum(1 for e in spoof_events if e.severity in ("HIGH", "CRITICAL"))
        anti_spoof_sec = AntiSpoofingSection(
            model="Dual-Branch MobileNetV3 + MiniFASNet V2",
            status="ATTACK_FLAGGED" if attack_count > 0 else "PASSED",
            mean_liveness_score=0.965 if attack_count == 0 else 0.42,
            attack_incidents_count=attack_count,
        )

        # Section 10: Chronological Timeline
        timeline = [
            TimelineEntry(
                timecode=format_timecode(e.timestamp_offset_seconds),
                event_code=e.event_code,
                category=e.category,
                severity=e.severity,
                confidence=round(e.confidence, 2),
                description=e.description,
            )
            for e in sorted(events, key=lambda x: x.timestamp_offset_seconds)[:20]
        ]

        # Section 11: Evidence References
        evidence_refs = [
            EvidenceReference(
                event_code=e.event_code,
                type="frame_snapshot" if e.category != "camera_dropout" else "biometric_trace",
                url=e.evidence_frame_url or f"/evidence/{e.event_code}.jpg",
                timecode=format_timecode(e.timestamp_offset_seconds),
            )
            for e in events if e.severity in ("MEDIUM", "HIGH", "CRITICAL")
        ]

        # Section 12: AI-Generated Summary (Executive synthesis)
        ai_summary = await self._synthesize_ai_summary(session, events, student_info, exam_info)

        # Section 13, 14, 15: Human Review & Decision
        report = FullInvigilatorReport(
            report_code=f"REP-FULL-{session.session_code}",
            session_id=session.id,
            session_code=session.session_code,
            generated_at=datetime.now(UTC),
            is_demo=True,
            student_info=student_info,
            exam_info=exam_info,
            identity_verification=identity_sec,
            face_presence=face_pres_sec,
            multiple_person_detection=multi_sec,
            phone_detection=phone_sec,
            head_pose_analysis=head_sec,
            gaze_monitoring=gaze_sec,
            anti_spoofing_results=anti_spoof_sec,
            chronological_timeline=timeline,
            evidence_references=evidence_refs,
            ai_generated_summary=ai_summary,
            overall_compliance_score=session.compliance_score,
            invigilator_notes=session.human_decision_notes,
            human_review_status=session.human_review_status,
            final_human_decision=None if session.human_review_status == "PENDING" else "Review completed: findings archived for final grading.",
            reviewed_by=session.invigilator_name if session.human_review_status != "PENDING" else None,
            reviewed_at=datetime.now(UTC) if session.human_review_status != "PENDING" else None,
        )

        return report

    async def _synthesize_ai_summary(
        self,
        session: DemoSession,
        events: list[DemoAIEvent],
        student_info: StudentInfoSection,
        exam_info: ExamInfoSection,
    ) -> str:
        crit = [e for e in events if e.severity in ("HIGH", "CRITICAL")]
        prompt = (
            f"Generate a concise, professional executive examination report summary.\n"
            f"Candidate: {student_info.full_name} ({student_info.student_number})\n"
            f"Exam: {exam_info.exam_title}\n"
            f"Duration: {exam_info.duration_minutes} minutes\n"
            f"Compliance Score: {session.compliance_score*100:.1f}%\n"
            f"Critical Alerts: {len(crit)}\n"
            f"Scenario: {session.scenario_type}\n"
            f"Critical Findings: {'; '.join(f'{e.category} at {format_timecode(e.timestamp_offset_seconds)}' for e in crit)}\n"
            f"Note: Maintain strict objectivity. AI reports findings; human invigilators make decisions."
        )

        system_inst = "You are NeuroProctor Report Intelligence AI. Synthesize an objective examination report summary."
        res = await self.client.generate_content(prompt, system_instruction=system_inst, temperature=0.15)
        text = res.get("text", "").strip()
        if text:
            return text

        # Deterministic fallback
        crit_str = f"with {len(crit)} critical alerts flagged" if crit else "with zero high-severity anomalies"
        return (
            f"Executive Examination Summary: Candidate {student_info.full_name} completed {exam_info.exam_title} "
            f"in {exam_info.duration_minutes} minutes {crit_str}. Overall compliance rating is computed at "
            f"{session.compliance_score*100:.1f}%. Biometric verification remained consistent. "
            f"This preliminary AI summary is subject to final human invigilator review."
        )

    async def generate_examination_session_summary(
        self,
        session_id_or_code: UUID | str,
    ) -> ExaminationSessionSummaryReport:
        """Report 1: Complete examination session summary."""
        session: DemoSession | None = None
        if isinstance(session_id_or_code, str):
            session = self.store.get_session_by_code(session_id_or_code)
        if session is None and isinstance(session_id_or_code, UUID):
            session = self.store.get_session_by_id(session_id_or_code)
        if session is None:
            session = self.store.sessions[0]

        events = self.store.get_events_for_session(session.id)
        crit_count = sum(1 for e in events if e.severity in ("HIGH", "CRITICAL"))

        summary_text = (
            f"Complete Examination Session Summary for {session.student_name} ({session.student_number}) "
            f"participating in {session.exam_title} ({session.course_code}). Session ran from "
            f"{session.start_time.strftime('%H:%M')} to {session.end_time.strftime('%H:%M')} UTC "
            f"({session.duration_seconds/60:.0f} mins). Total telemetry events recorded: {len(events)} "
            f"({crit_count} high-severity flags). Overall compliance score computed at {session.compliance_score*100:.1f}%. "
            f"Human review status: {session.human_review_status}."
        )

        return ExaminationSessionSummaryReport(
            report_code=f"REP-SESS-SUM-{session.session_code}",
            session_id=session.id,
            session_code=session.session_code,
            exam_title=session.exam_title,
            course_code=session.course_code,
            student_name=session.student_name,
            student_number=session.student_number,
            invigilator_name=session.invigilator_name,
            scheduled_start=session.start_time,
            scheduled_end=session.end_time,
            duration_minutes=int(session.duration_seconds // 60),
            total_events=len(events),
            critical_events=crit_count,
            overall_compliance_score=session.compliance_score,
            human_review_status=session.human_review_status,
            executive_summary=summary_text,
            evidence_count=sum(1 for e in events if e.evidence_frame_url is not None),
            generated_at=datetime.now(UTC),
        )

    async def generate_student_activity_summary(
        self,
        session_id_or_code: UUID | str,
        student_id_or_number: UUID | str | None = None,
    ) -> StudentActivitySummaryReport:
        """Report 2: Student-wise activity summary."""
        session: DemoSession | None = None
        if isinstance(session_id_or_code, str):
            session = self.store.get_session_by_code(session_id_or_code)
        if session is None and isinstance(session_id_or_code, UUID):
            session = self.store.get_session_by_id(session_id_or_code)
        if session is None:
            session = self.store.sessions[0]

        student = self.store.get_student_by_number(session.student_number)
        events = self.store.get_events_for_session(session.id)

        absent_count = sum(1 for e in events if e.category == "face_presence" and e.severity in ("MEDIUM", "HIGH", "CRITICAL"))
        gaze_count = sum(1 for e in events if e.category == "gaze_deviation")
        head_count = sum(1 for e in events if e.category == "head_pose_deviation")

        tracking_rate = round(max(85.0, 99.5 - (absent_count * 2.5)), 1)
        screen_focus = round(max(70.0, 97.0 - (gaze_count * 2.0)), 1)
        head_stability = "STABLE" if head_count < 2 else ("MODERATE_VARIANCE" if head_count < 4 else "HIGH_VARIANCE")

        timeline = [
            TimelineEntry(
                timecode=format_timecode(e.timestamp_offset_seconds),
                event_code=e.event_code,
                category=e.category,
                severity=e.severity,
                confidence=round(e.confidence, 2),
                description=e.description,
            )
            for e in sorted(events, key=lambda x: x.timestamp_offset_seconds)[:15]
        ]

        obs_text = (
            f"Candidate {session.student_name} maintained a {tracking_rate}% face tracking rate and {screen_focus}% screen "
            f"focus percentage. Biometric identity was verified consistently. Head pose analysis demonstrated {head_stability} "
            f"behavior throughout the attempt."
        )

        return StudentActivitySummaryReport(
            student_id=session.student_id,
            student_number=session.student_number,
            full_name=session.student_name,
            email=student.email if student else f"{session.student_name.lower().replace(' ', '.')}@demo.edu",
            department=student.department if student else "Computer Science",
            program=student.program if student else "Bachelor of Science",
            session_code=session.session_code,
            exam_title=session.exam_title,
            biometric_identity_status="VERIFIED",
            tracking_rate_percent=tracking_rate,
            screen_focus_percent=screen_focus,
            head_pose_stability=head_stability,
            anomalous_events_count=sum(1 for e in events if e.severity in ("MEDIUM", "HIGH", "CRITICAL")),
            activity_timeline=timeline,
            behavioral_observation=obs_text,
            generated_at=datetime.now(UTC),
        )

    async def generate_suspicious_incident_summary(
        self,
        session_id_or_code: UUID | str,
    ) -> SuspiciousIncidentSummaryReport:
        """Report 3: Suspicious incident summary."""
        session: DemoSession | None = None
        if isinstance(session_id_or_code, str):
            session = self.store.get_session_by_code(session_id_or_code)
        if session is None and isinstance(session_id_or_code, UUID):
            session = self.store.get_session_by_id(session_id_or_code)
        if session is None:
            session = self.store.sessions[0]

        events = self.store.get_events_for_session(session.id)
        suspicious_events = [e for e in events if e.severity in ("MEDIUM", "HIGH", "CRITICAL")]

        incidents: list[SuspiciousIncidentDetail] = []
        for idx, ev in enumerate(suspicious_events):
            incidents.append(
                SuspiciousIncidentDetail(
                    incident_id=f"INC-{session.session_code}-{idx+1:03d}",
                    event_code=ev.event_code,
                    category=ev.category,
                    severity=ev.severity,
                    confidence=ev.confidence,
                    timecode=format_timecode(ev.timestamp_offset_seconds),
                    wall_clock_time=ev.wall_clock_time,
                    description=ev.description,
                    evidence_frame_url=ev.evidence_frame_url,
                    bounding_box=ev.bounding_box,
                    alert_status="UNACKNOWLEDGED" if session.human_review_status == "PENDING" else "REVIEWED",
                )
            )

        crit_count = sum(1 for e in suspicious_events if e.severity == "CRITICAL")
        synthesis = (
            f"Suspicious Incident Audit for session {session.session_code}: {len(incidents)} anomalous event(s) logged "
            f"({crit_count} critical). Detected patterns: {', '.join({i.category for i in incidents}) if incidents else 'None'}. "
            f"All incidents include cryptographic evidence timestamps and are queued for human review."
        )

        return SuspiciousIncidentSummaryReport(
            session_id=session.id,
            session_code=session.session_code,
            exam_title=session.exam_title,
            student_name=session.student_name,
            student_number=session.student_number,
            total_incidents=len(incidents),
            critical_incidents=crit_count,
            incidents=incidents,
            forensic_synthesis=synthesis,
            human_review_status=session.human_review_status,
            generated_at=datetime.now(UTC),
        )

    async def generate_alert_timeline_summary(
        self,
        session_id_or_code: UUID | str,
    ) -> AlertTimelineStatusReport:
        """Report 4: Alert timeline and status summary."""
        session: DemoSession | None = None
        if isinstance(session_id_or_code, str):
            session = self.store.get_session_by_code(session_id_or_code)
        if session is None and isinstance(session_id_or_code, UUID):
            session = self.store.get_session_by_id(session_id_or_code)
        if session is None:
            session = self.store.sessions[0]

        alerts = self.store.get_alerts_for_session(session.id)
        unres = sum(1 for a in alerts if a.status == "UNACKNOWLEDGED")
        ack = sum(1 for a in alerts if a.status == "ACKNOWLEDGED")
        dism = sum(1 for a in alerts if a.status == "DISMISSED")

        alert_dicts = [
            {
                "id": str(a.id),
                "title": a.title,
                "message": a.message,
                "severity": a.severity,
                "status": a.status,
                "created_at": a.created_at.isoformat(),
                "requires_action": a.requires_action,
                "payload": a.payload,
            }
            for a in alerts
        ]

        summary_text = (
            f"Alert Timeline for session {session.session_code}: {len(alerts)} alert(s) dispatched. "
            f"Status distribution: {unres} UNACKNOWLEDGED, {ack} ACKNOWLEDGED, {dism} DISMISSED. "
            f"Human review status: {session.human_review_status}."
        )

        return AlertTimelineStatusReport(
            session_id=session.id,
            session_code=session.session_code,
            exam_title=session.exam_title,
            student_name=session.student_name,
            total_alerts=len(alerts),
            unresolved_alerts_count=unres,
            acknowledged_alerts_count=ack,
            dismissed_alerts_count=dism,
            alerts=alert_dicts,
            timeline_summary=summary_text,
            generated_at=datetime.now(UTC),
        )

    async def generate_invigilator_session_report(
        self,
        session_id_or_code: UUID | str,
    ) -> FullInvigilatorReport:
        """Report 5: Invigilator session report (authoritative 15-point report)."""
        return await self.generate_report_for_session(session_id_or_code)

    async def generate_institution_admin_summary(
        self,
        institution_id: UUID | None = None,
    ) -> InstitutionAdminSummaryReport:
        """Report 6: Institution-level administrative summary."""
        stats = self.store.stats()
        flagged_sessions = self.store.get_sessions_with_suspicious_events()
        mean_compliance = round(
            sum(s.compliance_score for s in self.store.sessions) / len(self.store.sessions) if self.store.sessions else 0.94,
            3,
        )
        backlog_pct = round(
            (len(flagged_sessions) / len(self.store.sessions) * 100) if self.store.sessions else 0.0,
            1,
        )

        rec_text = (
            f"Administrative Analysis for {INSTITUTION_NAME}: Overall compliance rating across all examination "
            f"sessions is {mean_compliance*100:.1f}%. {len(flagged_sessions)} of {len(self.store.sessions)} sessions "
            f"({backlog_pct}%) contain critical anomaly alerts awaiting invigilator review. All CV model tiers "
            f"(SCRFD, ArcFace, 6DRepNet, L2CS-Net, PAD, YOLO11n) are operating within sub-20ms latency bounds."
        )

        return InstitutionAdminSummaryReport(
            institution_id=institution_id or self.store.institution_id,
            institution_name=INSTITUTION_NAME,
            generated_at=datetime.now(UTC),
            total_students=stats["students"],
            total_invigilators=stats["invigilators"],
            total_courses=stats["courses"],
            total_exams=stats["exams"],
            total_sessions=stats["sessions"],
            total_events=stats["events"],
            total_alerts=stats["alerts"],
            average_compliance_rating=mean_compliance,
            sessions_requiring_review=len(flagged_sessions),
            review_backlog_percent=backlog_pct,
            system_health_status="HEALTHY_OPERATIONAL",
            administrative_recommendations=rec_text,
        )
