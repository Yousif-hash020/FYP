import sys
from datetime import datetime, timezone, timedelta
from uuid import UUID, uuid4

sys.path.insert(0, "apps/api/src")
sys.path.insert(0, "src")

from sqlalchemy import select, delete
from neuroproctor.modules.demo_university.persistence import DatabaseManager
from neuroproctor.modules.demo_university.models import (
    DemoGroupSessionRow,
    DemoSessionParticipantRow,
    DemoGroupSessionAssignmentHistoryRow,
    SessionLifecycleEventRow,
    DemoStudentSessionEventRow,
    DemoExamRow,
    DemoCourseRow,
    DemoInvigilatorRow,
    DemoStudentRow,
    DemoAdministratorRow,
)

mgr = DatabaseManager.get_instance()
with mgr.session_scope() as session:
    admin = session.scalar(select(DemoAdministratorRow))
    admin_id = admin.id if admin else uuid4()
    admin_email = admin.email if admin else "admin.samina@demo.neuroproctor.edu"
    inst_id = admin.institution_id if admin else UUID("00000000-0000-0000-0000-000000000001")

    courses = {c.code: c for c in session.scalars(select(DemoCourseRow)).all()}
    exams = {x.course_code: x for x in session.scalars(select(DemoExamRow)).all()}
    invigs = {i.staff_number: i for i in session.scalars(select(DemoInvigilatorRow)).all()}
    students = session.scalars(select(DemoStudentRow)).all()

    now = datetime(2026, 11, 22, 12, 0, 0, tzinfo=timezone.utc)

    # Clean existing non-GS-D19A0507 sessions if any
    existing_sessions = session.scalars(
        select(DemoGroupSessionRow).where(
            DemoGroupSessionRow.session_code.in_([
                "GS-CS101-01", "GS-CS401-01", "GS-MTH101-01", "GS-PHY101-01", "GS-EE201-01", "GS-CS301-01"
            ])
        )
    ).all()
    for es in existing_sessions:
        session.delete(es)
    session.flush()

    # 1. CS101 - SCHEDULED (Tomorrow, PENDING acceptance)
    invig_mustafa = invigs.get("INV-2026-001")
    exam_cs101 = exams.get("CS101")
    course_cs101 = courses.get("CS101")

    start_cs101 = datetime(2026, 11, 23, 9, 0, 0, tzinfo=timezone.utc)
    end_cs101 = datetime(2026, 11, 23, 11, 0, 0, tzinfo=timezone.utc)
    gs_cs101 = DemoGroupSessionRow(
        id=uuid4(),
        institution_id=inst_id,
        session_code="GS-CS101-01",
        title="CS101 - Introduction to Computing Examination",
        exam_id=exam_cs101.id if exam_cs101 else None,
        exam_title=exam_cs101.title if exam_cs101 else "Introduction to Computing - Midterm Examination",
        course_id=course_cs101.id if course_cs101 else None,
        course_code="CS101",
        primary_invigilator_id=invig_mustafa.id if invig_mustafa else None,
        primary_invigilator_name=invig_mustafa.full_name if invig_mustafa else "Dr. Mustafa Ahmed",
        scheduled_start=start_cs101,
        scheduled_end=end_cs101,
        duration_minutes=120,
        status="SCHEDULED",
        assignment_status="PENDING",
        timezone="UTC",
        room_location="Examination Hall A-101",
        assigned_at=now - timedelta(days=2),
        created_at=now - timedelta(days=2),
    )
    session.add(gs_cs101)
    session.flush()

    # Add participants
    for st in students[:10]:
        session.add(DemoSessionParticipantRow(
            id=uuid4(),
            institution_id=inst_id,
            group_session_id=gs_cs101.id,
            student_id=st.id,
            student_name=st.full_name,
            student_number=st.student_number,
            attendance_status="SCHEDULED",
            individual_monitoring_status="PENDING",
            compliance_score=1.0,
            is_demo=True,
        ))

    # Add assignment history & lifecycle events
    session.add(DemoGroupSessionAssignmentHistoryRow(
        id=uuid4(),
        institution_id=inst_id,
        group_session_id=gs_cs101.id,
        invigilator_id=invig_mustafa.id,
        invigilator_name=invig_mustafa.full_name,
        assigned_by=admin_id,
        assigned_at=now - timedelta(days=2),
        status="PENDING",
        created_at=now - timedelta(days=2),
    ))
    session.add(SessionLifecycleEventRow(
        id=uuid4(),
        institution_id=inst_id,
        group_session_id=gs_cs101.id,
        event_type="SESSION_CREATED",
        actor_id=admin_id,
        actor_role="admin",
        actor_email=admin_email,
        new_values={"title": gs_cs101.title, "session_code": gs_cs101.session_code},
        created_at=now - timedelta(days=2),
    ))
    session.add(SessionLifecycleEventRow(
        id=uuid4(),
        institution_id=inst_id,
        group_session_id=gs_cs101.id,
        event_type="SESSION_SCHEDULED",
        actor_id=admin_id,
        actor_role="admin",
        actor_email=admin_email,
        new_values={"start": str(start_cs101), "end": str(end_cs101), "duration": 120, "timezone": "UTC"},
        created_at=now - timedelta(days=2),
    ))
    session.add(SessionLifecycleEventRow(
        id=uuid4(),
        institution_id=inst_id,
        group_session_id=gs_cs101.id,
        event_type="INVIGILATOR_ASSIGNED",
        actor_id=admin_id,
        actor_role="admin",
        actor_email=admin_email,
        new_values={"invigilator_id": str(invig_mustafa.id), "invigilator_name": invig_mustafa.full_name},
        created_at=now - timedelta(days=2),
    ))

    # 2. CS401 - LIVE (Operating Systems, ACCEPTED, started at 08:05)
    invig_noor = invigs.get("INV-2026-002")
    exam_cs401 = exams.get("CS401")
    course_cs401 = courses.get("CS401")

    start_cs401 = datetime(2026, 11, 22, 8, 0, 0, tzinfo=timezone.utc)
    actual_start_cs401 = datetime(2026, 11, 22, 8, 5, 0, tzinfo=timezone.utc)
    end_cs401 = datetime(2026, 11, 22, 10, 0, 0, tzinfo=timezone.utc)
    gs_cs401 = DemoGroupSessionRow(
        id=uuid4(),
        institution_id=inst_id,
        session_code="GS-CS401-01",
        title="CS401 - Operating Systems Examination",
        exam_id=exam_cs401.id if exam_cs401 else None,
        exam_title=exam_cs401.title if exam_cs401 else "Operating Systems - Midterm Examination",
        course_id=course_cs401.id if course_cs401 else None,
        course_code="CS401",
        primary_invigilator_id=invig_noor.id if invig_noor else None,
        primary_invigilator_name=invig_noor.full_name if invig_noor else "Dr. Noor Chaudhry",
        scheduled_start=start_cs401,
        scheduled_end=end_cs401,
        actual_start=actual_start_cs401,
        actual_end=None,
        duration_minutes=120,
        status="LIVE",
        assignment_status="ACCEPTED",
        timezone="UTC",
        room_location="Computer Systems Lab 2",
        assigned_at=now - timedelta(days=3),
        responded_at=now - timedelta(days=2, hours=10),
        created_at=now - timedelta(days=3),
    )
    session.add(gs_cs401)
    session.flush()

    for st in students[10:18]:
        part_row = DemoSessionParticipantRow(
            id=uuid4(),
            institution_id=inst_id,
            group_session_id=gs_cs401.id,
            student_id=st.id,
            student_name=st.full_name,
            student_number=st.student_number,
            attendance_status="ATTENDED",
            individual_monitoring_status="ACTIVE",
            compliance_score=0.92,
            join_time=actual_start_cs401,
            is_demo=True,
        )
        session.add(part_row)
        session.flush()

        # Telemetry alert
        if st.student_number == students[10].student_number:
            session.add(DemoStudentSessionEventRow(
                id=uuid4(),
                institution_id=inst_id,
                group_session_id=gs_cs401.id,
                participant_id=part_row.id,
                student_id=st.id,
                event_code="EVT-LIVE-001",
                timestamp_offset_seconds=1200,
                wall_clock_time=actual_start_cs401 + timedelta(seconds=1200),
                category="PHONE_DETECTED",
                severity="HIGH",
                confidence=0.94,
                description="Cell phone detected on student desk during Operating Systems session.",
                is_demo=True,
            ))

    session.add(DemoGroupSessionAssignmentHistoryRow(
        id=uuid4(),
        institution_id=inst_id,
        group_session_id=gs_cs401.id,
        invigilator_id=invig_noor.id,
        invigilator_name=invig_noor.full_name,
        assigned_by=admin_id,
        assigned_at=now - timedelta(days=3),
        status="ACCEPTED",
        responded_at=now - timedelta(days=2, hours=10),
        created_at=now - timedelta(days=3),
    ))
    session.add(SessionLifecycleEventRow(
        id=uuid4(),
        institution_id=inst_id,
        group_session_id=gs_cs401.id,
        event_type="SESSION_CREATED",
        actor_id=admin_id,
        actor_role="admin",
        actor_email=admin_email,
        new_values={"title": gs_cs401.title, "session_code": gs_cs401.session_code},
        created_at=now - timedelta(days=3),
    ))
    session.add(SessionLifecycleEventRow(
        id=uuid4(),
        institution_id=inst_id,
        group_session_id=gs_cs401.id,
        event_type="DUTY_ACCEPTED",
        actor_id=invig_noor.id,
        actor_role="invigilator",
        actor_email=invig_noor.email,
        new_values={"assignment_status": "ACCEPTED"},
        created_at=now - timedelta(days=2, hours=10),
    ))
    session.add(SessionLifecycleEventRow(
        id=uuid4(),
        institution_id=inst_id,
        group_session_id=gs_cs401.id,
        event_type="SESSION_STARTED",
        actor_id=invig_noor.id,
        actor_role="invigilator",
        actor_email=invig_noor.email,
        new_values={"status": "LIVE", "actual_start": actual_start_cs401.isoformat()},
        created_at=actual_start_cs401,
    ))

    # 3. MATH101 - COMPLETED (Calculus I, completed on time)
    invig_yusuf = invigs.get("INV-2026-007")
    exam_math101 = exams.get("MATH101")
    course_math101 = courses.get("MATH101")

    start_math101 = datetime(2026, 11, 21, 10, 0, 0, tzinfo=timezone.utc)
    actual_start_math101 = datetime(2026, 11, 21, 10, 2, 0, tzinfo=timezone.utc)
    end_math101 = datetime(2026, 11, 21, 12, 0, 0, tzinfo=timezone.utc)
    actual_end_math101 = datetime(2026, 11, 21, 11, 58, 0, tzinfo=timezone.utc)

    gs_math101 = DemoGroupSessionRow(
        id=uuid4(),
        institution_id=inst_id,
        session_code="GS-MTH101-01",
        title="MATH101 - Calculus I Examination",
        exam_id=exam_math101.id if exam_math101 else None,
        exam_title=exam_math101.title if exam_math101 else "Calculus I - Midterm Examination",
        course_id=course_math101.id if course_math101 else None,
        course_code="MATH101",
        primary_invigilator_id=invig_yusuf.id if invig_yusuf else None,
        primary_invigilator_name=invig_yusuf.full_name if invig_yusuf else "Dr. Yusuf Akhtar",
        scheduled_start=start_math101,
        scheduled_end=end_math101,
        actual_start=actual_start_math101,
        actual_end=actual_end_math101,
        duration_minutes=120,
        status="COMPLETED",
        assignment_status="ACCEPTED",
        timezone="UTC",
        room_location="Mathematics Hall M-3",
        assigned_at=now - timedelta(days=5),
        responded_at=now - timedelta(days=4),
        created_at=now - timedelta(days=5),
    )
    session.add(gs_math101)
    session.flush()

    for st in students[18:30]:
        session.add(DemoSessionParticipantRow(
            id=uuid4(),
            institution_id=inst_id,
            group_session_id=gs_math101.id,
            student_id=st.id,
            student_name=st.full_name,
            student_number=st.student_number,
            attendance_status="ATTENDED",
            individual_monitoring_status="COMPLETED",
            compliance_score=0.97,
            join_time=actual_start_math101,
            leave_time=actual_end_math101,
            is_demo=True,
        ))

    session.add(DemoGroupSessionAssignmentHistoryRow(
        id=uuid4(),
        institution_id=inst_id,
        group_session_id=gs_math101.id,
        invigilator_id=invig_yusuf.id,
        invigilator_name=invig_yusuf.full_name,
        assigned_by=admin_id,
        assigned_at=now - timedelta(days=5),
        status="ACCEPTED",
        responded_at=now - timedelta(days=4),
        created_at=now - timedelta(days=5),
    ))
    session.add(SessionLifecycleEventRow(
        id=uuid4(),
        institution_id=inst_id,
        group_session_id=gs_math101.id,
        event_type="SESSION_CREATED",
        actor_id=admin_id,
        actor_role="admin",
        actor_email=admin_email,
        new_values={"title": gs_math101.title, "session_code": gs_math101.session_code},
        created_at=now - timedelta(days=5),
    ))
    session.add(SessionLifecycleEventRow(
        id=uuid4(),
        institution_id=inst_id,
        group_session_id=gs_math101.id,
        event_type="DUTY_ACCEPTED",
        actor_id=invig_yusuf.id,
        actor_role="invigilator",
        actor_email=invig_yusuf.email,
        new_values={"assignment_status": "ACCEPTED"},
        created_at=now - timedelta(days=4),
    ))
    session.add(SessionLifecycleEventRow(
        id=uuid4(),
        institution_id=inst_id,
        group_session_id=gs_math101.id,
        event_type="SESSION_STARTED",
        actor_id=invig_yusuf.id,
        actor_role="invigilator",
        actor_email=invig_yusuf.email,
        new_values={"status": "LIVE", "actual_start": actual_start_math101.isoformat()},
        created_at=actual_start_math101,
    ))
    session.add(SessionLifecycleEventRow(
        id=uuid4(),
        institution_id=inst_id,
        group_session_id=gs_math101.id,
        event_type="SESSION_COMPLETED",
        actor_id=invig_yusuf.id,
        actor_role="invigilator",
        actor_email=invig_yusuf.email,
        new_values={"status": "COMPLETED", "actual_end": actual_end_math101.isoformat()},
        created_at=actual_end_math101,
    ))

    # 4. PHYS101 - CANCELLED (Physics for Engineers, weather alert)
    invig_farhan = invigs.get("INV-2026-009")
    exam_phys101 = exams.get("PHYS101")
    course_phys101 = courses.get("PHYS101")

    start_phys101 = datetime(2026, 11, 22, 14, 0, 0, tzinfo=timezone.utc)
    end_phys101 = datetime(2026, 11, 22, 16, 0, 0, tzinfo=timezone.utc)
    cancel_time = datetime(2026, 11, 21, 14, 30, 0, tzinfo=timezone.utc)
    cancel_reason = "Severe campus weather alert and electrical failure in the Science Complex."

    gs_phys101 = DemoGroupSessionRow(
        id=uuid4(),
        institution_id=inst_id,
        session_code="GS-PHY101-01",
        title="PHYS101 - Physics for Engineers Examination",
        exam_id=exam_phys101.id if exam_phys101 else None,
        exam_title=exam_phys101.title if exam_phys101 else "Physics for Engineers - Midterm Examination",
        course_id=course_phys101.id if course_phys101 else None,
        course_code="PHYS101",
        primary_invigilator_id=invig_farhan.id if invig_farhan else None,
        primary_invigilator_name=invig_farhan.full_name if invig_farhan else "Dr. Farhan Butt",
        scheduled_start=start_phys101,
        scheduled_end=end_phys101,
        duration_minutes=120,
        status="CANCELLED",
        assignment_status="REVOKED",
        cancellation_reason=cancel_reason,
        canceled_at=cancel_time,
        canceled_by=admin_id,
        timezone="UTC",
        room_location="Physics Auditorium",
        assigned_at=now - timedelta(days=4),
        created_at=now - timedelta(days=4),
    )
    session.add(gs_phys101)
    session.flush()

    for st in students[30:36]:
        session.add(DemoSessionParticipantRow(
            id=uuid4(),
            institution_id=inst_id,
            group_session_id=gs_phys101.id,
            student_id=st.id,
            student_name=st.full_name,
            student_number=st.student_number,
            attendance_status="CANCELLED",
            individual_monitoring_status="CANCELLED",
            compliance_score=1.0,
            is_demo=True,
        ))

    session.add(DemoGroupSessionAssignmentHistoryRow(
        id=uuid4(),
        institution_id=inst_id,
        group_session_id=gs_phys101.id,
        invigilator_id=invig_farhan.id,
        invigilator_name=invig_farhan.full_name,
        assigned_by=admin_id,
        assigned_at=now - timedelta(days=4),
        status="REVOKED",
        decline_reason=f"Session cancelled: {cancel_reason}",
        responded_at=cancel_time,
        created_at=now - timedelta(days=4),
    ))
    session.add(SessionLifecycleEventRow(
        id=uuid4(),
        institution_id=inst_id,
        group_session_id=gs_phys101.id,
        event_type="SESSION_CREATED",
        actor_id=admin_id,
        actor_role="admin",
        actor_email=admin_email,
        new_values={"title": gs_phys101.title, "session_code": gs_phys101.session_code},
        created_at=now - timedelta(days=4),
    ))
    session.add(SessionLifecycleEventRow(
        id=uuid4(),
        institution_id=inst_id,
        group_session_id=gs_phys101.id,
        event_type="SESSION_CANCELED",
        actor_id=admin_id,
        actor_role="admin",
        actor_email=admin_email,
        reason=cancel_reason,
        new_values={"status": "CANCELLED", "cancellation_reason": cancel_reason, "canceled_at": cancel_time.isoformat()},
        created_at=cancel_time,
    ))

    # 5. EE201 - SCHEDULED (Digital Logic Design, Invigilator DECLINED)
    invig_layla = invigs.get("INV-2026-006")
    exam_ee201 = exams.get("EE201")
    course_ee201 = courses.get("EE201")

    start_ee201 = datetime(2026, 11, 24, 13, 0, 0, tzinfo=timezone.utc)
    end_ee201 = datetime(2026, 11, 24, 15, 0, 0, tzinfo=timezone.utc)
    decline_time = datetime(2026, 11, 21, 16, 0, 0, tzinfo=timezone.utc)
    decline_reason = "Conflicting departmental faculty symposium presentation and accreditation review meeting."

    gs_ee201 = DemoGroupSessionRow(
        id=uuid4(),
        institution_id=inst_id,
        session_code="GS-EE201-01",
        title="EE201 - Digital Logic Design Examination",
        exam_id=exam_ee201.id if exam_ee201 else None,
        exam_title=exam_ee201.title if exam_ee201 else "Digital Logic Design - Midterm Examination",
        course_id=course_ee201.id if course_ee201 else None,
        course_code="EE201",
        primary_invigilator_id=invig_layla.id if invig_layla else None,
        primary_invigilator_name=invig_layla.full_name if invig_layla else "Dr. Layla Ashraf",
        scheduled_start=start_ee201,
        scheduled_end=end_ee201,
        duration_minutes=120,
        status="SCHEDULED",
        assignment_status="DECLINED",
        decline_reason=decline_reason,
        timezone="UTC",
        room_location="Engineering Complex Room 204",
        assigned_at=now - timedelta(days=3),
        responded_at=decline_time,
        created_at=now - timedelta(days=3),
    )
    session.add(gs_ee201)
    session.flush()

    for st in students[36:44]:
        session.add(DemoSessionParticipantRow(
            id=uuid4(),
            institution_id=inst_id,
            group_session_id=gs_ee201.id,
            student_id=st.id,
            student_name=st.full_name,
            student_number=st.student_number,
            attendance_status="SCHEDULED",
            individual_monitoring_status="PENDING",
            compliance_score=1.0,
            is_demo=True,
        ))

    session.add(DemoGroupSessionAssignmentHistoryRow(
        id=uuid4(),
        institution_id=inst_id,
        group_session_id=gs_ee201.id,
        invigilator_id=invig_layla.id,
        invigilator_name=invig_layla.full_name,
        assigned_by=admin_id,
        assigned_at=now - timedelta(days=3),
        status="DECLINED",
        decline_reason=decline_reason,
        responded_at=decline_time,
        created_at=now - timedelta(days=3),
    ))
    session.add(SessionLifecycleEventRow(
        id=uuid4(),
        institution_id=inst_id,
        group_session_id=gs_ee201.id,
        event_type="SESSION_CREATED",
        actor_id=admin_id,
        actor_role="admin",
        actor_email=admin_email,
        new_values={"title": gs_ee201.title, "session_code": gs_ee201.session_code},
        created_at=now - timedelta(days=3),
    ))
    session.add(SessionLifecycleEventRow(
        id=uuid4(),
        institution_id=inst_id,
        group_session_id=gs_ee201.id,
        event_type="DUTY_DECLINED",
        actor_id=invig_layla.id,
        actor_role="invigilator",
        actor_email=invig_layla.email,
        reason=decline_reason,
        new_values={"assignment_status": "DECLINED"},
        created_at=decline_time,
    ))

    # 6. CS301 - REASSIGNED (Database Systems, Dr. Hiba -> Dr. Saad Sheikh)
    invig_hiba = invigs.get("INV-2026-004")
    invig_saad = invigs.get("INV-2026-003")
    exam_cs301 = exams.get("CS301")
    course_cs301 = courses.get("CS301")

    start_cs301 = datetime(2026, 11, 25, 10, 0, 0, tzinfo=timezone.utc)
    end_cs301 = datetime(2026, 11, 25, 12, 0, 0, tzinfo=timezone.utc)
    reassign_time = datetime(2026, 11, 21, 11, 0, 0, tzinfo=timezone.utc)
    reassign_reason = "Administrative load rebalancing across Computer Science faculty."

    gs_cs301 = DemoGroupSessionRow(
        id=uuid4(),
        institution_id=inst_id,
        session_code="GS-CS301-01",
        title="CS301 - Database Systems Examination",
        exam_id=exam_cs301.id if exam_cs301 else None,
        exam_title=exam_cs301.title if exam_cs301 else "Database Systems - Midterm Examination",
        course_id=course_cs301.id if course_cs301 else None,
        course_code="CS301",
        primary_invigilator_id=invig_saad.id if invig_saad else None,
        primary_invigilator_name=invig_saad.full_name if invig_saad else "Dr. Saad Sheikh",
        scheduled_start=start_cs301,
        scheduled_end=end_cs301,
        duration_minutes=120,
        status="SCHEDULED",
        assignment_status="PENDING",
        timezone="UTC",
        room_location="Database Lab 1",
        assigned_at=reassign_time,
        created_at=now - timedelta(days=5),
    )
    session.add(gs_cs301)
    session.flush()

    for st in students[40:50]:
        session.add(DemoSessionParticipantRow(
            id=uuid4(),
            institution_id=inst_id,
            group_session_id=gs_cs301.id,
            student_id=st.id,
            student_name=st.full_name,
            student_number=st.student_number,
            attendance_status="SCHEDULED",
            individual_monitoring_status="PENDING",
            compliance_score=1.0,
            is_demo=True,
        ))

    # History 1: Hiba revoked
    session.add(DemoGroupSessionAssignmentHistoryRow(
        id=uuid4(),
        institution_id=inst_id,
        group_session_id=gs_cs301.id,
        invigilator_id=invig_hiba.id,
        invigilator_name=invig_hiba.full_name,
        assigned_by=admin_id,
        assigned_at=now - timedelta(days=5),
        status="REVOKED",
        decline_reason=f"Revoked for reassignment: {reassign_reason}",
        responded_at=reassign_time,
        created_at=now - timedelta(days=5),
    ))
    # History 2: Saad pending
    session.add(DemoGroupSessionAssignmentHistoryRow(
        id=uuid4(),
        institution_id=inst_id,
        group_session_id=gs_cs301.id,
        invigilator_id=invig_saad.id,
        invigilator_name=invig_saad.full_name,
        assigned_by=admin_id,
        assigned_at=reassign_time,
        status="PENDING",
        created_at=reassign_time,
    ))

    session.add(SessionLifecycleEventRow(
        id=uuid4(),
        institution_id=inst_id,
        group_session_id=gs_cs301.id,
        event_type="SESSION_CREATED",
        actor_id=admin_id,
        actor_role="admin",
        actor_email=admin_email,
        new_values={"title": gs_cs301.title, "session_code": gs_cs301.session_code},
        created_at=now - timedelta(days=5),
    ))
    session.add(SessionLifecycleEventRow(
        id=uuid4(),
        institution_id=inst_id,
        group_session_id=gs_cs301.id,
        event_type="INVIGILATOR_ASSIGNED",
        actor_id=admin_id,
        actor_role="admin",
        actor_email=admin_email,
        new_values={"invigilator_id": str(invig_hiba.id), "invigilator_name": invig_hiba.full_name},
        created_at=now - timedelta(days=5),
    ))
    session.add(SessionLifecycleEventRow(
        id=uuid4(),
        institution_id=inst_id,
        group_session_id=gs_cs301.id,
        event_type="INVIGILATOR_REASSIGNED",
        actor_id=admin_id,
        actor_role="admin",
        actor_email=admin_email,
        reason=reassign_reason,
        previous_values={"invigilator_id": str(invig_hiba.id), "invigilator_name": invig_hiba.full_name},
        new_values={"invigilator_id": str(invig_saad.id), "invigilator_name": invig_saad.full_name},
        created_at=reassign_time,
    ))

    session.commit()
    print("Successfully seeded all 6 genuine examination sessions with full lifecycles, histories, and audit events!")
