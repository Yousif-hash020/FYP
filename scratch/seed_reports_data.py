import uuid
from datetime import datetime, UTC
from sqlalchemy import select
from neuroproctor.modules.demo_university.persistence import DatabaseManager
from neuroproctor.modules.demo_university.models import (
    DemoGroupSessionRow,
    DemoSessionParticipantRow,
    DemoStudentSessionEventRow,
    SessionLifecycleEventRow,
    DemoStudentRow,
    DemoExamRow,
    DemoCourseRow,
    DemoInvigilatorRow
)

def seed_mth101_events_and_multi_session():
    print("=== SEEDING REALISTIC REPORT TEST DATA ===")
    with DatabaseManager.get_instance().session_scope() as session:
        # 1. Seed events for GS-MTH101-01 (COMPLETED session with authentic incidents)
        mth = session.scalar(select(DemoGroupSessionRow).where(DemoGroupSessionRow.session_code == 'GS-MTH101-01'))
        if not mth:
            print("GS-MTH101-01 not found!")
            return
        
        participants = session.scalars(
            select(DemoSessionParticipantRow).where(DemoSessionParticipantRow.group_session_id == mth.id)
        ).all()
        
        # Check existing events
        existing_evs = session.scalars(
            select(DemoStudentSessionEventRow).where(DemoStudentSessionEventRow.group_session_id == mth.id)
        ).all()
        
        if not existing_evs and len(participants) >= 5:
            print(f"Adding realistic monitoring events to GS-MTH101-01 ({mth.id})...")
            p_hiba = participants[0]     # Hiba Ahmed
            p_usman = participants[1]    # Usman Qureshi
            p_layla = participants[2]    # Layla Siddiqui
            p_yusuf = participants[3]    # Yusuf Farooq
            p_zahra = participants[4]    # Zahra Akhtar

            events_to_add = [
                # Critical Phone Incident
                DemoStudentSessionEventRow(
                    id=uuid.uuid4(),
                    institution_id=mth.institution_id,
                    group_session_id=mth.id,
                    participant_id=p_layla.id,
                    student_id=p_layla.student_id,
                    event_code="EVT-MTH-001",
                    timestamp_offset_seconds=1420,
                    wall_clock_time=datetime(2026, 11, 21, 10, 25, 40),
                    category="PHONE_DETECTION",
                    severity="CRITICAL",
                    confidence=0.96,
                    bounding_box="[0.42, 0.65, 0.58, 0.88]",
                    description="Mobile phone handset detected resting beside test paper on desk.",
                    evidence_frame_url="/evidence/mth101_phone_layla.jpg",
                    is_demo=True
                ),
                # High Multiple Faces Incident
                DemoStudentSessionEventRow(
                    id=uuid.uuid4(),
                    institution_id=mth.institution_id,
                    group_session_id=mth.id,
                    participant_id=p_yusuf.id,
                    student_id=p_yusuf.student_id,
                    event_code="EVT-MTH-002",
                    timestamp_offset_seconds=2280,
                    wall_clock_time=datetime(2026, 11, 21, 10, 40, 0),
                    category="MULTIPLE_FACES",
                    severity="HIGH",
                    confidence=0.89,
                    bounding_box="[0.10, 0.20, 0.35, 0.55]",
                    description="Secondary unauthorized individual observed leaning over candidate workstation.",
                    evidence_frame_url="/evidence/mth101_mult_yusuf.jpg",
                    is_demo=True
                ),
                # Medium Sustained Gaze Diversion
                DemoStudentSessionEventRow(
                    id=uuid.uuid4(),
                    institution_id=mth.institution_id,
                    group_session_id=mth.id,
                    participant_id=p_hiba.id,
                    student_id=p_hiba.student_id,
                    event_code="EVT-MTH-003",
                    timestamp_offset_seconds=3100,
                    wall_clock_time=datetime(2026, 11, 21, 10, 53, 40),
                    category="GAZE_DEVIATION",
                    severity="MEDIUM",
                    confidence=0.84,
                    bounding_box="[0.30, 0.25, 0.50, 0.60]",
                    description="Sustained lateral eye gaze diversion away from exam workspace for 18 seconds.",
                    evidence_frame_url="/evidence/mth101_gaze_hiba.jpg",
                    is_demo=True
                ),
                # Low Normal Writing-at-desk observation (Explicitly non-cheating!)
                DemoStudentSessionEventRow(
                    id=uuid.uuid4(),
                    institution_id=mth.institution_id,
                    group_session_id=mth.id,
                    participant_id=p_usman.id,
                    student_id=p_usman.student_id,
                    event_code="EVT-MTH-004",
                    timestamp_offset_seconds=950,
                    wall_clock_time=datetime(2026, 11, 21, 10, 17, 50),
                    category="WRITING_AT_DESK",
                    severity="LOW",
                    confidence=0.92,
                    bounding_box="[0.28, 0.40, 0.62, 0.85]",
                    description="Downward head pose and focused gaze aligned with physical paper calculations - normal writing posture.",
                    evidence_frame_url="/evidence/mth101_write_usman.jpg",
                    is_demo=True
                ),
                # Low Camera Dropout / Tracking Gap
                DemoStudentSessionEventRow(
                    id=uuid.uuid4(),
                    institution_id=mth.institution_id,
                    group_session_id=mth.id,
                    participant_id=p_zahra.id,
                    student_id=p_zahra.student_id,
                    event_code="EVT-MTH-005",
                    timestamp_offset_seconds=4200,
                    wall_clock_time=datetime(2026, 11, 21, 11, 12, 0),
                    category="CAMERA_DROPOUT",
                    severity="LOW",
                    confidence=0.98,
                    bounding_box="[]",
                    description="Transient camera stream interruption for 5 seconds; biometric tracking re-established.",
                    evidence_frame_url="/evidence/mth101_drop_zahra.jpg",
                    is_demo=True
                ),
            ]
            for ev in events_to_add:
                session.add(ev)
            
            # Update participants compliance scores
            p_layla.individual_monitoring_status = "CONFIRMED_ANOMALIES"
            p_layla.compliance_score = 0.62
            p_layla.critical_events = 1
            p_layla.total_events = 1

            p_yusuf.individual_monitoring_status = "UNDER_REVIEW"
            p_yusuf.compliance_score = 0.75
            p_yusuf.critical_events = 0
            p_yusuf.total_events = 1

            p_hiba.individual_monitoring_status = "UNDER_REVIEW"
            p_hiba.compliance_score = 0.82
            p_hiba.critical_events = 0
            p_hiba.total_events = 1

            p_usman.individual_monitoring_status = "CLEARED"
            p_usman.compliance_score = 0.98
            p_usman.critical_events = 0
            p_usman.total_events = 1

            p_zahra.individual_monitoring_status = "CLEARED"
            p_zahra.compliance_score = 0.95
            p_zahra.critical_events = 0
            p_zahra.total_events = 1

            print("✓ Added 5 realistic events to GS-MTH101-01")

        # 2. Add second session for CS101 (Requirement 15H: Exam containing multiple sessions)
        cs101_exam = session.scalar(select(DemoExamRow).where(DemoExamRow.course_code == 'CS101'))
        if cs101_exam:
            existing_s2 = session.scalar(select(DemoGroupSessionRow).where(DemoGroupSessionRow.session_code == 'GS-CS101-02'))
            if not existing_s2:
                print("Adding second session GS-CS101-02 for CS101...")
                invig = session.scalar(select(DemoInvigilatorRow).where(DemoInvigilatorRow.full_name.like('%Mustafa%')))
                if not invig:
                    invig = session.scalars(select(DemoInvigilatorRow)).first()
                
                s2 = DemoGroupSessionRow(
                    id=uuid.uuid4(),
                    institution_id=cs101_exam.institution_id,
                    session_code="GS-CS101-02",
                    title="CS101 - Introduction to Computing (Sitting 2 / Afternoon Batch)",
                    exam_id=cs101_exam.id,
                    exam_title=cs101_exam.title,
                    course_id=cs101_exam.course_id,
                    course_code="CS101",
                    primary_invigilator_id=invig.id,
                    primary_invigilator_name=invig.full_name,
                    scheduled_start=datetime(2026, 11, 26, 14, 0, 0),
                    scheduled_end=datetime(2026, 11, 26, 16, 0, 0),
                    actual_start=None,
                    actual_end=None,
                    duration_minutes=120,
                    status="SCHEDULED",
                    assignment_status="ACCEPTED",
                    decline_reason=None,
                    assigned_at=datetime(2026, 11, 22, 9, 0, 0),
                    responded_at=datetime(2026, 11, 22, 9, 30, 0),
                    room_location="Lab B-204",
                    timezone="Asia/Karachi",
                    cancellation_reason=None,
                    canceled_at=None,
                    canceled_by=None,
                    is_demo=True,
                    created_at=datetime(2026, 11, 22, 8, 30, 0)
                )
                session.add(s2)
                session.flush()

                # Add lifecycle event
                session.add(SessionLifecycleEventRow(
                    id=uuid.uuid4(),
                    institution_id=s2.institution_id,
                    group_session_id=s2.id,
                    event_type="SESSION_CREATED",
                    actor_id=None,
                    actor_role="exam_admin",
                    actor_email="admin.samina@demo.neuroproctor.edu",
                    previous_values=None,
                    new_values={"session_code": "GS-CS101-02", "title": s2.title},
                    reason="Created Afternoon Batch for CS101 final sitting",
                    created_at=s2.created_at
                ))
                session.add(SessionLifecycleEventRow(
                    id=uuid.uuid4(),
                    institution_id=s2.institution_id,
                    group_session_id=s2.id,
                    event_type="DUTY_ACCEPTED",
                    actor_id=invig.id,
                    actor_role="invigilator",
                    actor_email="invigilator.mustafa@demo.neuroproctor.edu",
                    previous_values={"assignment_status": "PENDING"},
                    new_values={"assignment_status": "ACCEPTED"},
                    reason="Accepted exam duty via direct confirmation",
                    created_at=datetime(2026, 11, 22, 9, 30, 0)
                ))

                # Add 4 participants
                students = session.scalars(select(DemoStudentRow).limit(4)).all()
                for st in students:
                    session.add(DemoSessionParticipantRow(
                        id=uuid.uuid4(),
                        institution_id=s2.institution_id,
                        group_session_id=s2.id,
                        student_id=st.id,
                        student_name=st.full_name,
                        student_number=st.student_number,
                        join_time=None,
                        leave_time=None,
                        attendance_status="REGISTERED",
                        individual_monitoring_status="PENDING",
                        compliance_score=1.0,
                        total_events=0,
                        critical_events=0,
                        is_demo=True
                    ))
                print("✓ Created GS-CS101-02 with 4 registered candidates")

        session.commit()
    print("=== SEEDING COMPLETED SUCCESSFULLY ===")

if __name__ == "__main__":
    seed_mth101_events_and_multi_session()
