"""Acceptance test suite for NP-FEATURE-21: Automatic Face-Verified Exam Attendance.

Tests A through N covering:
- ArcFace biometric verification & automatic PRESENT status
- Independent session-specific attendance isolation (Session A vs Session B)
- Finalization of unverified students to ABSENT on completed session with coverage
- Inadequate coverage producing REVIEW_REQUIRED (no false absence)
- Unknown face handling & no biometric leakage
- Repeated detections & deduplication
- Scheduled & Canceled session handling
- Admin & Invigilator Attendance summary endpoints
- Smart Reports reconciliation
- Authorized manual review override with mandatory audit reason
- Database integrity and lifecycle audit logs
"""

from __future__ import annotations

import asyncio
from datetime import UTC, datetime, timedelta
import os
from uuid import UUID, uuid4

import numpy as np
import pytest
from sqlalchemy import select, func, or_

from neuroproctor.common.errors import ApiError
from neuroproctor.modules.ai_orchestrator.inference_service import CentralFaceAIService
from neuroproctor.modules.demo_university.models import (
    DemoCourseRow,
    DemoExamRow,
    DemoGroupSessionRow,
    DemoInvigilatorRow,
    DemoSessionParticipantRow,
    DemoStudentRow,
    ExamSessionAttendanceRow,
    SessionLifecycleEventRow,
)
from neuroproctor.modules.demo_university.persistence import DatabaseManager
from neuroproctor.modules.group_sessions.models import (
    CreateGroupSessionRequest,
    FinishGroupSessionRequest,
    StartGroupSessionRequest,
)
from neuroproctor.modules.group_sessions.service import GroupSessionService
from neuroproctor.modules.invigilators.models import InvigilatorCredentialRow
from neuroproctor.modules.reports.repository import ReportRepository
from neuroproctor.modules.identity.models import UserSession

INST_ID = UUID("11111111-1111-1111-1111-111111111111")
ADMIN_ID = UUID("22222222-2222-2222-2222-222222222222")

# Three Pilot Students
YOUSAF_ROLL = "SP23-BCS-158"
ADAM_ROLL = "SP23-BCS-156"
HAMZA_ROLL = "SP23-BCS-183"

YOUSAF_IMG = "university_media/SP23/BCS/C/SP23-BCS-158/front.jpg"
ADAM_IMG = "university_media/SP23/BCS/C/SP23-BCS-156/front.jpg"
HAMZA_IMG = "university_media/SP23/BCS/C/SP23-BCS-183/front.jpg"


@pytest.fixture(scope="module")
def setup_pilot_data():
    """Sets up the isolated test course, exam, invigilator, and pilot students."""
    db = DatabaseManager.get_instance()
    db.init_db()

    with db.session_scope() as session:
        # 1. Course
        course = session.scalar(select(DemoCourseRow).where(DemoCourseRow.institution_id == INST_ID))
        if not course:
            course = DemoCourseRow(
                id=uuid4(),
                institution_id=INST_ID,
                code="CS-ATTEND",
                name="Automated Attendance Verification",
                department="Computer Science",
                credits=3,
                term="Fall 2026",
                is_demo=True,
            )
            session.add(course)
            session.flush()

        # 2. Invigilator
        invig = session.scalar(select(DemoInvigilatorRow).where(DemoInvigilatorRow.institution_id == INST_ID))
        if not invig:
            invig = DemoInvigilatorRow(
                id=uuid4(),
                institution_id=INST_ID,
                staff_number="INV-ATTEND-01",
                full_name="Prof. Attendance Examiner",
                email="attendance.invigilator@nu.edu.pk",
                department="Computer Science",
                is_demo=True,
            )
            session.add(invig)
            session.flush()

        cred = session.scalar(select(InvigilatorCredentialRow).where(InvigilatorCredentialRow.email == invig.email))
        if not cred:
            now_t = datetime.now(UTC)
            cred = InvigilatorCredentialRow(
                id=uuid4(),
                institution_id=INST_ID,
                invigilator_id=invig.id,
                staff_number=invig.staff_number,
                full_name=invig.full_name,
                department=invig.department,
                email=invig.email,
                password_hash="argon2id$dummy",
                status="ACTIVE",
                created_at=now_t,
                updated_at=now_t,
            )
            session.add(cred)

        # 3. Pilot Students in DemoStudentRow
        pilot_data = [
            (YOUSAF_ROLL, "Muhammade Yousaf", "sp23-bcs-158@nu.edu.pk"),
            (ADAM_ROLL, "Adam Ali", "sp23-bcs-156@nu.edu.pk"),
            (HAMZA_ROLL, "Hamza Riaz", "sp23-bcs-183@nu.edu.pk"),
        ]
        stu_map = {}
        for roll, name, email in pilot_data:
            st = session.scalar(
                select(DemoStudentRow).where(
                    DemoStudentRow.institution_id == INST_ID,
                    DemoStudentRow.student_number == roll,
                )
            )
            if not st:
                st = DemoStudentRow(
                    id=uuid4(),
                    institution_id=INST_ID,
                    student_number=roll,
                    full_name=name,
                    email=email,
                    department="Computer Science",
                    program="BCS",
                    year_of_study=3,
                    enrolled_at=datetime.now(UTC),
                    is_demo=True,
                )
                session.add(st)
                session.flush()
            stu_map[roll] = st

        # Clean up any leftover test group sessions for this course / invigilator
        test_titles = [
            "Session A - Midterm Morning",
            "Session B - Midterm Afternoon",
            "Session D - Camera Dropout Test",
            "Session C - Cancelled Pre-Exam Test",
        ]
        leftover_sessions = session.scalars(
            select(DemoGroupSessionRow).where(
                or_(
                    DemoGroupSessionRow.title.in_(test_titles),
                    DemoGroupSessionRow.primary_invigilator_id == invig.id,
                )
            )
        ).all()
        for los in leftover_sessions:
            session.query(ExamSessionAttendanceRow).filter(ExamSessionAttendanceRow.session_id == los.id).delete()
            session.query(DemoSessionParticipantRow).filter(DemoSessionParticipantRow.group_session_id == los.id).delete()
            session.query(SessionLifecycleEventRow).filter(SessionLifecycleEventRow.group_session_id == los.id).delete()
            session.delete(los)
        session.flush()

        old_exams = session.scalars(select(DemoExamRow).where(DemoExamRow.course_id == course.id)).all()
        for oe in old_exams:
            session.delete(oe)
        session.flush()

        # 4. Exam
        now = datetime.now(UTC)
        exam = DemoExamRow(
            id=uuid4(),
            institution_id=INST_ID,
            course_id=course.id,
            course_code=course.code,
            title="Biometric Attendance Examination",
            duration_minutes=90,
            scheduled_start=now + timedelta(hours=1),
            scheduled_end=now + timedelta(hours=2, minutes=30),
            invigilator_id=invig.id,
            invigilator_name=invig.full_name,
            ruleset={"allowed_materials": [], "proctoring_level": "strict"},
            status="SCHEDULED",
            is_demo=True,
        )
        session.add(exam)
        session.flush()

        course_id = course.id
        invig_id = invig.id
        exam_id = exam.id
        stu_ids = [s.id for s in stu_map.values()]

    return {
        "course_id": course_id,
        "invig_id": invig_id,
        "exam_id": exam_id,
        "student_ids": stu_ids,
        "student_map": stu_map,
    }


@pytest.fixture(scope="module")
def central_ai():
    """Warms up the central face AI inference pipeline on actual models."""
    svc = CentralFaceAIService.get_instance()
    svc.initialize_models()
    return svc


@pytest.fixture(scope="module")
def group_service():
    return GroupSessionService()


def test_automatic_attendance_full_lifecycle(setup_pilot_data, central_ai, group_service):
    """Executes the full NP-FEATURE-21 targeted acceptance matrix (Tests A through N)."""
    async def _run():
        data = setup_pilot_data
        exam_id = data["exam_id"]
        invig_id = data["invig_id"]
        stu_ids = data["student_ids"]
        db = DatabaseManager.get_instance()
    
        now = datetime.now(UTC)
        sched_start_a = now - timedelta(hours=8)
        sched_end_a = now - timedelta(hours=6)
    
        # -------------------------------------------------------------------------
        # Create Session A and Session B with 3 pilot students
        # -------------------------------------------------------------------------
        req_a = CreateGroupSessionRequest(
            exam_id=exam_id,
            title="Session A - Midterm Morning",
            primary_invigilator_id=invig_id,
            student_ids=stu_ids,
            scheduled_start=sched_start_a,
            scheduled_end=sched_end_a,
            room_location="Hall Alpha",
        )
        sess_a = await group_service.create_group_session(
            institution_id=INST_ID,
            admin_id=ADMIN_ID,
            admin_email="admin@nu.edu.pk",
            req=req_a,
        )
        session_a_id = sess_a.id
    
        # -------------------------------------------------------------------------
        # TEST H: SCHEDULED session does not mark attendance (starts in NOT_STARTED)
        # -------------------------------------------------------------------------
        with db.session_scope() as s:
            att_rows = s.scalars(
                select(ExamSessionAttendanceRow).where(ExamSessionAttendanceRow.session_id == session_a_id)
            ).all()
            assert len(att_rows) == 3, f"Expected 3 attendance records, got {len(att_rows)}"
            for a in att_rows:
                assert a.attendance_status == "NOT_STARTED", f"Scheduled student should be NOT_STARTED, got {a.attendance_status}"
                assert a.verification_observation_count == 0
    
        # Verification attempt while session is SCHEDULED is rejected
        pre_result = GroupSessionService.record_face_verification_attendance(
            group_session_id=session_a_id,
            matched_identifier=YOUSAF_ROLL,
            confidence=0.66,
        )
        assert pre_result is None, "Scheduled session must not record attendance before live start"
    
        # -------------------------------------------------------------------------
        # Transition Session A to LIVE (Invigilator accepts duty first)
        # -------------------------------------------------------------------------
        await group_service.respond_to_assignment(
            institution_id=INST_ID,
            session_identifier=session_a_id,
            user_id=invig_id,
            user_email="attendance.invigilator@nu.edu.pk",
            action="ACCEPT",
        )
        start_resp = group_service.start_group_session(
            institution_id=INST_ID,
            session_identifier=session_a_id,
            user_id=invig_id,
            user_email="attendance.invigilator@nu.edu.pk",
            role="invigilator",
        )
        assert start_resp.status == "LIVE"
    
        with db.session_scope() as s:
            att_rows = s.scalars(
                select(ExamSessionAttendanceRow).where(ExamSessionAttendanceRow.session_id == session_a_id)
            ).all()
            for a in att_rows:
                assert a.attendance_status == "PENDING_VERIFICATION"
    
        # -------------------------------------------------------------------------
        # TEST A: Valid verification of SP23-BCS-158 marks PRESENT for Session A
        # -------------------------------------------------------------------------
        with open(YOUSAF_IMG, "rb") as f:
            yousaf_bytes = f.read()
    
        res_y = await central_ai.submit_frame(
            group_session_id=session_a_id,
            camera_source="laptop_webcam",
            image_bytes=yousaf_bytes,
        )
        assert len(res_y["candidates"]) >= 1
        cand_y = res_y["candidates"][0]
        assert cand_y["identity_status"] in ("MATCH_VERIFIED", "VERIFIED")
        assert cand_y["attendance_status"] == "PRESENT"
    
        with db.session_scope() as s:
            att_y = s.scalar(
                select(ExamSessionAttendanceRow).where(
                    ExamSessionAttendanceRow.session_id == session_a_id,
                    ExamSessionAttendanceRow.canonical_roll_number == YOUSAF_ROLL,
                )
            )
            assert att_y is not None
            assert att_y.attendance_status == "PRESENT", f"Expected PRESENT, got {att_y.attendance_status}"
            assert att_y.verification_method == "ARCFACE_AUTOMATIC"
            assert att_y.first_verified_at is not None
            assert att_y.verification_confidence >= 0.35
            assert att_y.verification_observation_count >= 1
            yousaf_first_ts = att_y.first_verified_at
    
        # -------------------------------------------------------------------------
        # TEST B: Valid verification of SP23-BCS-156 marks PRESENT for Session A
        # -------------------------------------------------------------------------
        with open(ADAM_IMG, "rb") as f:
            adam_bytes = f.read()
    
        res_a = await central_ai.submit_frame(
            group_session_id=session_a_id,
            camera_source="laptop_webcam",
            image_bytes=adam_bytes,
        )
        assert len(res_a["candidates"]) >= 1
        cand_a = res_a["candidates"][0]
        assert cand_a["identity_status"] in ("MATCH_VERIFIED", "VERIFIED")
        assert cand_a["attendance_status"] == "PRESENT"
    
        with db.session_scope() as s:
            att_a = s.scalar(
                select(ExamSessionAttendanceRow).where(
                    ExamSessionAttendanceRow.session_id == session_a_id,
                    ExamSessionAttendanceRow.canonical_roll_number == ADAM_ROLL,
                )
            )
            assert att_a is not None
            assert att_a.attendance_status == "PRESENT"
            assert att_a.verification_method == "ARCFACE_AUTOMATIC"
    
        # -------------------------------------------------------------------------
        # TEST F: Repeated detections do not create duplicate attendance
        # -------------------------------------------------------------------------
        res_y2 = await central_ai.submit_frame(
            group_session_id=session_a_id,
            camera_source="laptop_webcam",
            image_bytes=yousaf_bytes,
        )
        with db.session_scope() as s:
            y_rows = s.scalars(
                select(ExamSessionAttendanceRow).where(
                    ExamSessionAttendanceRow.session_id == session_a_id,
                    ExamSessionAttendanceRow.canonical_roll_number == YOUSAF_ROLL,
                )
            ).all()
            assert len(y_rows) == 1, "Enforce unique(session_id, student_id): no duplicate attendance records"
            assert y_rows[0].verification_observation_count >= 2
            # First timestamp is immutable
            assert y_rows[0].first_verified_at == yousaf_first_ts
    
        # -------------------------------------------------------------------------
        # TEST E: Unknown face does not receive another student's roll number
        # -------------------------------------------------------------------------
        # Synthetic random noise image that contains no enrolled identity
        noise_img = np.random.randint(0, 255, (480, 640, 3), dtype=np.uint8)
        import cv2
        _, noise_bytes = cv2.imencode(".jpg", noise_img)
        noise_bytes = noise_bytes.tobytes()
    
        res_noise = await central_ai.submit_frame(
            group_session_id=session_a_id,
            camera_source="laptop_webcam",
            image_bytes=noise_bytes,
        )
        for c in res_noise.get("candidates", []):
            assert c["candidate_id"] != HAMZA_ROLL
            assert c["identity_status"] != "MATCH_VERIFIED"
            assert c["attendance_status"] != "PRESENT"
    
        # Hamza should still be PENDING_VERIFICATION in Session A
        with db.session_scope() as s:
            att_h = s.scalar(
                select(ExamSessionAttendanceRow).where(
                    ExamSessionAttendanceRow.session_id == session_a_id,
                    ExamSessionAttendanceRow.canonical_roll_number == HAMZA_ROLL,
                )
            )
            assert att_h.attendance_status == "PENDING_VERIFICATION"
    
        # -------------------------------------------------------------------------
        # TEST G: Wrong student/roll mapping cannot update attendance
        # -------------------------------------------------------------------------
        bogus_res = GroupSessionService.record_face_verification_attendance(
            group_session_id=session_a_id,
            matched_identifier="NON-EXISTENT-ROLL-999",
            confidence=0.99,
        )
        assert bogus_res is None, "Candidate not in session roster must be ignored"
    
        # -------------------------------------------------------------------------
        # TEST C: SP23-BCS-183 not verified in covered Session A is finalized ABSENT
        # -------------------------------------------------------------------------
        finish_resp = group_service.finish_group_session(
            institution_id=INST_ID,
            session_identifier=session_a_id,
            user_id=invig_id,
            user_email="attendance.invigilator@nu.edu.pk",
            role="invigilator",
            req=FinishGroupSessionRequest(had_monitoring_coverage=True),
        )
        assert finish_resp.status == "COMPLETED"
    
        with db.session_scope() as s:
            att_y = s.scalar(
                select(ExamSessionAttendanceRow).where(
                    ExamSessionAttendanceRow.session_id == session_a_id,
                    ExamSessionAttendanceRow.canonical_roll_number == YOUSAF_ROLL,
                )
            )
            att_a = s.scalar(
                select(ExamSessionAttendanceRow).where(
                    ExamSessionAttendanceRow.session_id == session_a_id,
                    ExamSessionAttendanceRow.canonical_roll_number == ADAM_ROLL,
                )
            )
            att_h = s.scalar(
                select(ExamSessionAttendanceRow).where(
                    ExamSessionAttendanceRow.session_id == session_a_id,
                    ExamSessionAttendanceRow.canonical_roll_number == HAMZA_ROLL,
                )
            )
            assert att_y.attendance_status == "PRESENT", "Verified student remains PRESENT"
            assert att_a.attendance_status == "PRESENT", "Verified student remains PRESENT"
            assert att_h.attendance_status == "ABSENT", "Unverified student in covered session finalizes to ABSENT"
            assert att_h.verification_method == "COVERED_UNVERIFIED_ABSENCE"
    
        # -------------------------------------------------------------------------
        # TEST D: Hamza in Session B independently marks PRESENT without altering Session A
        # -------------------------------------------------------------------------
        sched_start_b = now - timedelta(hours=5)
        sched_end_b = now - timedelta(hours=3)
        req_b = CreateGroupSessionRequest(
            exam_id=exam_id,
            title="Session B - Midterm Afternoon",
            primary_invigilator_id=invig_id,
            student_ids=stu_ids,
            scheduled_start=sched_start_b,
            scheduled_end=sched_end_b,
            room_location="Hall Beta",
        )
        sess_b = await group_service.create_group_session(
            institution_id=INST_ID,
            admin_id=ADMIN_ID,
            admin_email="admin@nu.edu.pk",
            req=req_b,
        )
        session_b_id = sess_b.id
    
        await group_service.respond_to_assignment(
            institution_id=INST_ID,
            session_identifier=session_b_id,
            user_id=invig_id,
            user_email="attendance.invigilator@nu.edu.pk",
            action="ACCEPT",
        )
        group_service.start_group_session(
            institution_id=INST_ID,
            session_identifier=session_b_id,
            user_id=invig_id,
            user_email="attendance.invigilator@nu.edu.pk",
            role="invigilator",
        )
    
        with open(HAMZA_IMG, "rb") as f:
            hamza_bytes = f.read()
    
        res_hb = await central_ai.submit_frame(
            group_session_id=session_b_id,
            camera_source="laptop_webcam",
            image_bytes=hamza_bytes,
        )
        assert len(res_hb["candidates"]) >= 1
        cand_hb = res_hb["candidates"][0]
        assert cand_hb["identity_status"] in ("MATCH_VERIFIED", "VERIFIED")
        assert cand_hb["attendance_status"] == "PRESENT"
    
        with db.session_scope() as s:
            # In Session B: Hamza is PRESENT
            att_hb = s.scalar(
                select(ExamSessionAttendanceRow).where(
                    ExamSessionAttendanceRow.session_id == session_b_id,
                    ExamSessionAttendanceRow.canonical_roll_number == HAMZA_ROLL,
                )
            )
            assert att_hb.attendance_status == "PRESENT"
    
            # In Session A: Hamza is still ABSENT! No cross-session pollution!
            att_ha = s.scalar(
                select(ExamSessionAttendanceRow).where(
                    ExamSessionAttendanceRow.session_id == session_a_id,
                    ExamSessionAttendanceRow.canonical_roll_number == HAMZA_ROLL,
                )
            )
            assert att_ha.attendance_status == "ABSENT", "Session A attendance must remain immutable!"
    
        # -------------------------------------------------------------------------
        # TEST J: Inadequate camera coverage results in REVIEW_REQUIRED, not false absence
        # -------------------------------------------------------------------------
        sched_start_d = now - timedelta(hours=2)
        sched_end_d = now - timedelta(minutes=10)
        req_d = CreateGroupSessionRequest(
            exam_id=exam_id,
            title="Session D - Camera Dropout Test",
            primary_invigilator_id=invig_id,
            student_ids=stu_ids,
            scheduled_start=sched_start_d,
            scheduled_end=sched_end_d,
            room_location="Hall Delta",
        )
        sess_d = await group_service.create_group_session(
            institution_id=INST_ID,
            admin_id=ADMIN_ID,
            admin_email="admin@nu.edu.pk",
            req=req_d,
        )
        await group_service.respond_to_assignment(
            institution_id=INST_ID,
            session_identifier=sess_d.id,
            user_id=invig_id,
            user_email="attendance.invigilator@nu.edu.pk",
            action="ACCEPT",
        )
        group_service.start_group_session(
            institution_id=INST_ID,
            session_identifier=sess_d.id,
            user_id=invig_id,
            user_email="attendance.invigilator@nu.edu.pk",
            role="invigilator",
        )
        # Finish with had_monitoring_coverage = False
        group_service.finish_group_session(
            institution_id=INST_ID,
            session_identifier=sess_d.id,
            user_id=invig_id,
            user_email="attendance.invigilator@nu.edu.pk",
            role="invigilator",
            req=FinishGroupSessionRequest(had_monitoring_coverage=False),
        )
        with db.session_scope() as s:
            att_d = s.scalars(
                select(ExamSessionAttendanceRow).where(ExamSessionAttendanceRow.session_id == sess_d.id)
            ).all()
            for a in att_d:
                assert a.attendance_status == "REVIEW_REQUIRED", f"Inadequate coverage must yield REVIEW_REQUIRED, not {a.attendance_status}"
                assert a.verification_method == "INADEQUATE_CAMERA_COVERAGE"
    
        # -------------------------------------------------------------------------
        # TEST I: CANCELED session does not produce false absence (NOT_APPLICABLE)
        # -------------------------------------------------------------------------
        sched_start_c = now + timedelta(hours=10)
        sched_end_c = now + timedelta(hours=12)
        req_c = CreateGroupSessionRequest(
            exam_id=exam_id,
            title="Session C - Cancelled Pre-Exam Test",
            primary_invigilator_id=invig_id,
            student_ids=stu_ids,
            scheduled_start=sched_start_c,
            scheduled_end=sched_end_c,
            room_location="Hall Gamma",
        )
        sess_c = await group_service.create_group_session(
            institution_id=INST_ID,
            admin_id=ADMIN_ID,
            admin_email="admin@nu.edu.pk",
            req=req_c,
        )
        group_service.cancel_group_session(
            institution_id=INST_ID,
            session_identifier=sess_c.id,
            admin_id=ADMIN_ID,
            reason="Severe weather university closure",
        )
        with db.session_scope() as s:
            att_c = s.scalars(
                select(ExamSessionAttendanceRow).where(ExamSessionAttendanceRow.session_id == sess_c.id)
            ).all()
            for a in att_c:
                assert a.attendance_status == "NOT_APPLICABLE", f"Cancelled session should be NOT_APPLICABLE, not {a.attendance_status}"
    
        # -------------------------------------------------------------------------
        # TEST K: Attendance Summary Endpoint
        # -------------------------------------------------------------------------
        summary_a = group_service.get_session_attendance_summary(INST_ID, session_a_id)
        assert summary_a.total_registered == 3
        assert summary_a.present_count == 2
        assert summary_a.absent_count == 1
        assert summary_a.attendance_percentage == 66.7
        assert len(summary_a.records) == 3
        # Check that zero raw embeddings leak
        raw_dict = summary_a.model_dump()
        assert "embedding" not in str(raw_dict).lower(), "Raw biometric embedding leakage prohibited!"
    
        # -------------------------------------------------------------------------
        # TEST L: Smart Reports Integration (NP-BUG-20 reconciled values)
        # -------------------------------------------------------------------------
        report_repo = ReportRepository.__new__(ReportRepository)
        mock_admin_session = UserSession(
            session_id=str(uuid4()),
            csrf_token="test-csrf-token",
            issuer="test-issuer",
            subject=str(ADMIN_ID),
            display_name="Test Admin",
            email="admin@nu.edu.pk",
            authenticated_at=int(datetime.now(UTC).timestamp()),
            expires_at=int((datetime.now(UTC) + timedelta(hours=8)).timestamp()),
            institution_id=INST_ID,
            role="university_admin",
        )
        rep_a = await report_repo.get_session_smart_report(mock_admin_session, session_a_id)
        assert rep_a.status == "COMPLETED"
        cand_map = {c.student_number: c for c in rep_a.candidates}
        assert cand_map[YOUSAF_ROLL].attendance_status == "PRESENT"
        assert cand_map[ADAM_ROLL].attendance_status == "PRESENT"
        assert cand_map[HAMZA_ROLL].attendance_status == "ABSENT"
        att_sum = rep_a.ai_monitoring.get("attendance_summary", {})
        assert att_sum.get("present_count") == 2
        assert att_sum.get("absent_count") == 1
    
        # -------------------------------------------------------------------------
        # TEST M: Manual override requires authorization and reason
        # -------------------------------------------------------------------------
        with pytest.raises(ApiError) as exc_reason:
            group_service.manual_review_attendance(
                institution_id=INST_ID,
                session_identifier=session_a_id,
                student_id=data["student_map"][HAMZA_ROLL].id,
                new_status="PRESENT",
                reason="",  # Missing mandatory reason
                reviewer_id=ADMIN_ID,
                reviewer_email="admin@nu.edu.pk",
                reviewer_role="university_admin",
            )
        assert exc_reason.value.status_code == 400
    
        # Valid manual override by Admin
        updated_summary = group_service.manual_review_attendance(
            institution_id=INST_ID,
            session_identifier=session_a_id,
            student_id=data["student_map"][HAMZA_ROLL].id,
            new_status="PRESENT",
            reason="Candidate physically present at Desk 3; verified with national CNIC card by proctor",
            reviewer_id=ADMIN_ID,
            reviewer_email="admin@nu.edu.pk",
            reviewer_role="university_admin",
        )
        assert updated_summary.present_count == 3
        assert updated_summary.absent_count == 0
    
        with db.session_scope() as s:
            att_h_override = s.scalar(
                select(ExamSessionAttendanceRow).where(
                    ExamSessionAttendanceRow.session_id == session_a_id,
                    ExamSessionAttendanceRow.canonical_roll_number == HAMZA_ROLL,
                )
            )
            assert att_h_override.attendance_status == "PRESENT"
            assert att_h_override.verification_method == "MANUAL_PROCTOR_OVERRIDE"
            assert att_h_override.manually_reviewed_by == "admin@nu.edu.pk"
            assert "CNIC card" in att_h_override.manual_review_reason
    
        # -------------------------------------------------------------------------
        # TEST N: Database record counts and audit history
        # -------------------------------------------------------------------------
        with db.session_scope() as s:
            lifecycle_events = s.scalars(
                select(SessionLifecycleEventRow).where(
                    SessionLifecycleEventRow.group_session_id == session_a_id
                )
            ).all()
            event_types = [ev.event_type for ev in lifecycle_events]
            assert "SESSION_STARTED" in event_types
            assert "SESSION_COMPLETED" in event_types
            assert "ATTENDANCE_MANUALLY_OVERRIDDEN" in event_types

    asyncio.run(_run())
