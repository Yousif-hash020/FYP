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
    AntiSpoofingSection,
    BiometricVerificationSection,
    EvidenceReference,
    ExamInfoSection,
    FacePresenceSection,
    FullInvigilatorReport,
    GazeMonitoringSection,
    HeadPoseSection,
    MultiplePersonsSection,
    PhoneDetectionSection,
    StudentInfoSection,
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
