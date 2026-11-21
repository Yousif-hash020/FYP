"""Phase 1B Step 03: Group Examination & Session Management Integration Tests.

Validates:
1. Admin examination management linked to institutional courses.
2. Multi-student group session atomic creation with participant records.
3. Strict conflict detection (students and invigilators).
4. Invigilator account activation state checks (active vs invited/disabled).
5. Invigilator assignment lifecycle (PENDING -> ACCEPTED / DECLINED).
6. Admin reassignment workflow and access revocation.
7. Assignment-based authorization hardening (access granted ONLY if ACCEPTED).
8. Strict timing separation (scheduled vs actual timing).
9. Cross-worker persistence across application re-instantiation.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
import secrets
from uuid import UUID, uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, or_, select

from neuroproctor.common.config import Settings
from neuroproctor.common.database import Base
from neuroproctor.common.email_service import EmailService
from neuroproctor.main import create_app
from neuroproctor.modules.demo_university.models import (
    DemoCourseRow,
    DemoExamRow,
    DemoGroupSessionAssignmentHistoryRow,
    DemoGroupSessionRow,
    DemoInvigilatorRow,
    DemoSessionParticipantRow,
    DemoStudentRow,
)
from neuroproctor.modules.demo_university.persistence import DatabaseManager
from neuroproctor.modules.identity.passwords import hash_password
from neuroproctor.modules.invigilators.models import InvigilatorCredentialRow

ADMIN_EMAIL = "admin.samina@demo.neuroproctor.edu"
ADMIN_PASSWORD = "SaminaSecure#9872!"

INVIG_PASS = "ValidProctor#2026!"


def _ensure_invig_cred(session, invig, status="ACTIVE", password=INVIG_PASS) -> InvigilatorCredentialRow:
    """Helper to ensure an invigilator record has an active, valid credential in the database."""
    cred = session.scalar(
        select(InvigilatorCredentialRow).where(
            or_(
                InvigilatorCredentialRow.invigilator_id == invig.id,
                func.lower(InvigilatorCredentialRow.email) == invig.email.lower(),
            )
        )
    )
    if not cred:
        cred = InvigilatorCredentialRow(
            id=uuid4(),
            invigilator_id=invig.id,
            institution_id=invig.institution_id,
            staff_number=invig.staff_number,
            email=invig.email,
            password_hash=hash_password(password) if password else None,
            full_name=invig.full_name,
            department=invig.department,
            role="invigilator",
            status=status,
            failed_attempts=0,
            created_at=datetime.now(UTC),
            updated_at=datetime.now(UTC),
        )
        session.add(cred)
    else:
        cred.invigilator_id = invig.id
        cred.status = status
        if password:
            cred.password_hash = hash_password(password)
    session.flush()
    return cred


def _login(client: TestClient, email: str, password: str) -> tuple[dict, str]:
    """Helper: logs in user and extracts csrf token from cookie or response."""
    res = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert res.status_code == 200, f"Login failed for {email}: {res.text}"
    data = res.json()
    csrf = client.cookies.get("np_csrf") or data.get("csrf_token", "")
    return data, csrf


@pytest.fixture(scope="module")
def app_client():
    settings = Settings(environment="test")
    app = create_app(settings)
    client = TestClient(app, raise_server_exceptions=False)
    yield client


@pytest.fixture(scope="module", autouse=True)
def cleanup_group_sessions():
    from sqlalchemy import text
    db = DatabaseManager.get_instance()
    with db.session_scope() as s:
        s.execute(text("DELETE FROM group_session_assignment_history"))
        s.execute(text("DELETE FROM session_participants"))
        s.execute(text("DELETE FROM group_sessions"))
    yield
    with db.session_scope() as s:
        s.execute(text("DELETE FROM group_session_assignment_history"))
        s.execute(text("DELETE FROM session_participants"))
        s.execute(text("DELETE FROM group_sessions"))


@pytest.fixture(autouse=True)
def ensure_clean_outbox():
    EmailService.clear_outbox()
    yield
    EmailService.clear_outbox()


# =============================================================================
# 1. ADMIN EXAMINATION MANAGEMENT
# =============================================================================

def test_01_admin_creates_new_examination_linked_to_course(app_client):
    """University Admins can create examinations linked to courses in the Demo University."""
    _, csrf = _login(app_client, ADMIN_EMAIL, ADMIN_PASSWORD)

    # 1. Fetch available courses
    courses_res = app_client.get("/api/v1/group-sessions/courses")
    assert courses_res.status_code == 200
    courses = courses_res.json()
    assert len(courses) >= 1
    target_course = courses[0]

    # 2. Create new exam
    exam_title = f"Final Exam Automation {uuid4().hex[:6]}"
    create_res = app_client.post(
        "/api/v1/group-sessions/exams",
        headers={"X-CSRF-Token": csrf},
        json={
            "course_id": target_course["id"],
            "title": exam_title,
            "duration_minutes": 120,
            "ruleset": {"camera_required": True, "screen_required": True},
        },
    )
    assert create_res.status_code == 201
    exam = create_res.json()
    assert exam["title"] == exam_title
    assert exam["course_code"] == target_course["code"]
    assert exam["duration_minutes"] == 120
    assert exam["status"] == "SCHEDULED"

    # 3. Verify in database
    db = DatabaseManager.get_instance()
    with db.session_scope() as session:
        db_exam = session.scalar(select(DemoExamRow).where(DemoExamRow.id == UUID(exam["id"])))
        assert db_exam is not None
        assert db_exam.title == exam_title


def test_02_admin_exam_creation_fails_for_nonexistent_course(app_client):
    """Creating an exam for a non-existent course returns 404 COURSE_NOT_FOUND."""
    _, csrf = _login(app_client, ADMIN_EMAIL, ADMIN_PASSWORD)

    fake_course_id = str(uuid4())
    create_res = app_client.post(
        "/api/v1/group-sessions/exams",
        headers={"X-CSRF-Token": csrf},
        json={
            "course_id": fake_course_id,
            "title": "Invalid Course Exam",
            "duration_minutes": 90,
        },
    )
    assert create_res.status_code == 404
    assert create_res.json()["code"] == "COURSE_NOT_FOUND"


# =============================================================================
# 2. GROUP SESSION CREATION & PARTICIPANTS ATOMIC TRANSACTION
# =============================================================================

def test_03_group_session_atomic_creation_with_participants(app_client):
    """Admin creates a group session with multiple students and an active invigilator."""
    _, csrf = _login(app_client, ADMIN_EMAIL, ADMIN_PASSWORD)

    db = DatabaseManager.get_instance()
    with db.session_scope() as session:
        exam = session.scalars(select(DemoExamRow)).first()
        students = session.scalars(select(DemoStudentRow)).all()[:4]
        student_ids = [str(s.id) for s in students]

        # Find an active invigilator
        invig = session.scalars(select(DemoInvigilatorRow)).first()
        cred = session.scalar(
            select(InvigilatorCredentialRow).where(InvigilatorCredentialRow.invigilator_id == invig.id)
        )
        assert cred is not None
        cred.status = "ACTIVE"
        cred.password_hash = hash_password(INVIG_PASS)
        invig_id = str(invig.id)
        invig_email = invig.email

    now = datetime.now(UTC)
    start_dt = now + timedelta(days=2, hours=10)
    end_dt = start_dt + timedelta(minutes=90)

    session_title = f"Group Exam Cohort A {uuid4().hex[:4]}"
    create_res = app_client.post(
        "/api/v1/group-sessions",
        headers={"X-CSRF-Token": csrf},
        json={
            "exam_id": str(exam.id),
            "title": session_title,
            "primary_invigilator_id": invig_id,
            "scheduled_start": start_dt.isoformat(),
            "scheduled_end": end_dt.isoformat(),
            "student_ids": student_ids,
            "room_location": "Hall 101-A",
        },
    )
    assert create_res.status_code == 201
    group_sess = create_res.json()
    assert group_sess["session_code"].startswith("GS-")
    assert group_sess["title"] == session_title
    assert group_sess["participant_count"] == 4
    assert group_sess["assignment_status"] == "PENDING"
    assert group_sess["status"] == "SCHEDULED"
    assert group_sess["actual_start"] is None
    assert group_sess["actual_end"] is None
    assert group_sess["duration_minutes"] == 90

    # Verify atomic database persistence
    sess_id = UUID(group_sess["id"])
    with db.session_scope() as session:
        gs_row = session.scalar(select(DemoGroupSessionRow).where(DemoGroupSessionRow.id == sess_id))
        assert gs_row is not None
        assert gs_row.assignment_status == "PENDING"

        part_rows = session.scalars(
            select(DemoSessionParticipantRow).where(DemoSessionParticipantRow.group_session_id == sess_id)
        ).all()
        assert len(part_rows) == 4
        for p in part_rows:
            assert p.attendance_status == "SCHEDULED"
            assert p.individual_monitoring_status == "ACTIVE"

        history_rows = session.scalars(
            select(DemoGroupSessionAssignmentHistoryRow).where(
                DemoGroupSessionAssignmentHistoryRow.group_session_id == sess_id
            )
        ).all()
        assert len(history_rows) == 1
        assert history_rows[0].status == "PENDING"
        assert history_rows[0].invigilator_id == UUID(invig_id)

    # Verify notification in outbox
    outbox = EmailService.get_outbox()
    assert len(outbox) >= 1
    assign_email = next((e for e in outbox if e.to_email == invig_email), None)
    assert assign_email is not None
    assert "New Examination Assignment" in assign_email.subject


# =============================================================================
# 3. CONFLICT DETECTION (STUDENTS & INVIGILATORS)
# =============================================================================

def test_04_group_session_conflict_detection_students(app_client):
    """Scheduling an overlapping session with already scheduled students fails with 409 conflict."""
    _, csrf = _login(app_client, ADMIN_EMAIL, ADMIN_PASSWORD)

    db = DatabaseManager.get_instance()
    with db.session_scope() as session:
        exam = session.scalars(select(DemoExamRow)).first()
        invigs = session.scalars(select(DemoInvigilatorRow)).all()
        # Find active invigilator 2
        invig2 = invigs[1]
        cred2 = _ensure_invig_cred(session, invig2, status="ACTIVE", password=INVIG_PASS)

        # Get existing group session
        existing_gs = session.scalars(select(DemoGroupSessionRow)).first()
        assert existing_gs is not None
        # Get one student from this existing session
        part = session.scalars(
            select(DemoSessionParticipantRow).where(DemoSessionParticipantRow.group_session_id == existing_gs.id)
        ).first()
        assert part is not None
        conflicted_student_id = str(part.student_id)

        # Time overlap window
        start_overlap = existing_gs.scheduled_start + timedelta(minutes=10)
        end_overlap = existing_gs.scheduled_end + timedelta(minutes=30)

    # 1. Conflict Check Endpoint returns student conflict details
    chk_res = app_client.post(
        "/api/v1/group-sessions/check-conflicts",
        headers={"X-CSRF-Token": csrf},
        json={
            "scheduled_start": start_overlap.isoformat(),
            "scheduled_end": end_overlap.isoformat(),
            "student_ids": [conflicted_student_id],
        },
    )
    assert chk_res.status_code == 200
    chk_data = chk_res.json()
    assert chk_data["has_conflicts"] is True
    assert len(chk_data["student_conflicts"]) == 1
    assert chk_data["student_conflicts"][0]["student_id"] == conflicted_student_id

    # 2. Attempting to create group session with this student rejected with 409
    create_res = app_client.post(
        "/api/v1/group-sessions",
        headers={"X-CSRF-Token": csrf},
        json={
            "exam_id": str(exam.id),
            "title": "Conflicting Student Session",
            "primary_invigilator_id": str(invig2.id),
            "scheduled_start": start_overlap.isoformat(),
            "scheduled_end": end_overlap.isoformat(),
            "student_ids": [conflicted_student_id],
        },
    )
    assert create_res.status_code == 409
    assert create_res.json()["code"] == "STUDENT_SCHEDULE_CONFLICT"


def test_05_group_session_conflict_detection_invigilator(app_client):
    """Scheduling an overlapping session for the same invigilator fails with 409 conflict."""
    _, csrf = _login(app_client, ADMIN_EMAIL, ADMIN_PASSWORD)

    db = DatabaseManager.get_instance()
    with db.session_scope() as session:
        exam = session.scalars(select(DemoExamRow)).first()
        existing_gs = session.scalars(select(DemoGroupSessionRow)).first()
        assigned_invig_id = str(existing_gs.primary_invigilator_id)

        # Pick different students who are not in the first session
        first_students = {
            p.student_id
            for p in session.scalars(
                select(DemoSessionParticipantRow).where(DemoSessionParticipantRow.group_session_id == existing_gs.id)
            ).all()
        }
        free_students = [
            str(s.id) for s in session.scalars(select(DemoStudentRow)).all() if s.id not in first_students
        ][:2]

        start_overlap = existing_gs.scheduled_start + timedelta(minutes=15)
        end_overlap = existing_gs.scheduled_end + timedelta(minutes=15)

    # 1. Conflict Check Endpoint returns invigilator conflict
    chk_res = app_client.post(
        "/api/v1/group-sessions/check-conflicts",
        headers={"X-CSRF-Token": csrf},
        json={
            "scheduled_start": start_overlap.isoformat(),
            "scheduled_end": end_overlap.isoformat(),
            "invigilator_id": assigned_invig_id,
            "student_ids": free_students,
        },
    )
    assert chk_res.status_code == 200
    chk_data = chk_res.json()
    assert chk_data["has_conflicts"] is True
    assert chk_data["invigilator_conflict"] is not None
    assert chk_data["invigilator_conflict"]["invigilator_id"] == assigned_invig_id

    # 2. Creating session with overlapping invigilator rejected with 409
    create_res = app_client.post(
        "/api/v1/group-sessions",
        headers={"X-CSRF-Token": csrf},
        json={
            "exam_id": str(exam.id),
            "title": "Conflicting Invigilator Session",
            "primary_invigilator_id": assigned_invig_id,
            "scheduled_start": start_overlap.isoformat(),
            "scheduled_end": end_overlap.isoformat(),
            "student_ids": free_students,
        },
    )
    assert create_res.status_code == 409
    assert create_res.json()["code"] == "INVIGILATOR_SCHEDULE_CONFLICT"


# =============================================================================
# 4. INVIGILATOR ACCOUNT STATUS ENFORCEMENT
# =============================================================================

def test_06_cannot_assign_unactivated_or_disabled_invigilator(app_client):
    """Admin cannot assign an invigilator whose credential status is not ACTIVE."""
    _, csrf = _login(app_client, ADMIN_EMAIL, ADMIN_PASSWORD)

    db = DatabaseManager.get_instance()
    with db.session_scope() as session:
        exam = session.scalars(select(DemoExamRow)).first()
        student = session.scalars(select(DemoStudentRow)).first()
        # Find invigilator that is INVITED or set to DISABLED
        invigs = session.scalars(select(DemoInvigilatorRow)).all()
        target_invig = invigs[2]
        cred = _ensure_invig_cred(session, target_invig, status="DISABLED")
        invig_id = str(target_invig.id)

    now = datetime.now(UTC)
    start_dt = now + timedelta(days=5)
    end_dt = start_dt + timedelta(hours=2)

    res = app_client.post(
        "/api/v1/group-sessions",
        headers={"X-CSRF-Token": csrf},
        json={
            "exam_id": str(exam.id),
            "title": "Disabled Invig Assignment Session",
            "primary_invigilator_id": invig_id,
            "scheduled_start": start_dt.isoformat(),
            "scheduled_end": end_dt.isoformat(),
            "student_ids": [str(student.id)],
        },
    )
    assert res.status_code == 400
    assert res.json()["code"] == "INVIGILATOR_NOT_ACTIVE"

    # Reset invigilator status to ACTIVE
    with db.session_scope() as session:
        invig = session.scalar(select(DemoInvigilatorRow).where(DemoInvigilatorRow.id == UUID(invig_id)))
        if invig:
            _ensure_invig_cred(session, invig, status="ACTIVE", password=INVIG_PASS)


# =============================================================================
# 5. INVIGILATOR ASSIGNMENT ACCEPTANCE WORKFLOW
# =============================================================================

def test_07_invigilator_accepts_assignment(app_client):
    """Assigned invigilator accepts assignment; status transitions to ACCEPTED."""
    # Find existing pending session
    db = DatabaseManager.get_instance()
    with db.session_scope() as session:
        gs = session.scalar(
            select(DemoGroupSessionRow).where(DemoGroupSessionRow.assignment_status == "PENDING")
        )
        assert gs is not None
        session_id = str(gs.id)
        invig_id = gs.primary_invigilator_id

        invig = session.scalar(select(DemoInvigilatorRow).where(DemoInvigilatorRow.id == invig_id))
        cred = _ensure_invig_cred(session, invig, status="ACTIVE", password=INVIG_PASS)
        invig_email = cred.email

    # Log in as this assigned invigilator
    invig_client = TestClient(create_app(Settings(environment="test")), raise_server_exceptions=False)
    _, invig_csrf = _login(invig_client, invig_email, INVIG_PASS)

    # Before accepting: candidate roster is redacted (participants == [])
    pending_details = invig_client.get(f"/api/v1/group-sessions/{session_id}")
    assert pending_details.status_code == 200
    assert pending_details.json()["participants"] == []

    # Accept assignment
    accept_res = invig_client.post(
        f"/api/v1/group-sessions/{session_id}/respond",
        headers={"X-CSRF-Token": invig_csrf},
        json={"action": "ACCEPT"},
    )
    assert accept_res.status_code == 200
    res_data = accept_res.json()
    assert res_data["assignment_status"] == "ACCEPTED"
    assert res_data["responded_at"] is not None
    # Crucial: scheduled timing is preserved and actual timing is NOT started
    assert res_data["actual_start"] is None
    assert res_data["actual_end"] is None

    # After accepting: full candidate roster is accessible
    accepted_details = invig_client.get(f"/api/v1/group-sessions/{session_id}")
    assert accepted_details.status_code == 200
    assert len(accepted_details.json()["participants"]) > 0

    # Verify history in database
    with db.session_scope() as session:
        gs_db = session.scalar(select(DemoGroupSessionRow).where(DemoGroupSessionRow.id == UUID(session_id)))
        assert gs_db.assignment_status == "ACCEPTED"
        assert gs_db.responded_at is not None

        history = session.scalars(
            select(DemoGroupSessionAssignmentHistoryRow).where(
                DemoGroupSessionAssignmentHistoryRow.group_session_id == UUID(session_id)
            )
        ).all()
        assert any(h.status == "ACCEPTED" for h in history)

    # Verify admin notification in outbox
    outbox = EmailService.get_outbox()
    accept_notice = next((e for e in outbox if "Assignment Accepted" in e.subject), None)
    assert accept_notice is not None


# =============================================================================
# 6. INVIGILATOR ASSIGNMENT DECLINE WORKFLOW
# =============================================================================

def test_08_invigilator_declines_assignment_with_reason(app_client):
    """Assigned invigilator declines assignment with optional reason; alerts admin."""
    _, csrf = _login(app_client, ADMIN_EMAIL, ADMIN_PASSWORD)

    # Create a new session for decline test
    db = DatabaseManager.get_instance()
    with db.session_scope() as session:
        exam = session.scalars(select(DemoExamRow)).first()
        students = session.scalars(select(DemoStudentRow)).all()[5:7]
        invig = session.scalars(select(DemoInvigilatorRow)).all()[3]
        cred = _ensure_invig_cred(session, invig, status="ACTIVE", password=INVIG_PASS)
        invig_id = str(invig.id)
        invig_email = cred.email

    now = datetime.now(UTC)
    start_dt = now + timedelta(days=10)
    end_dt = start_dt + timedelta(hours=2)

    create_res = app_client.post(
        "/api/v1/group-sessions",
        headers={"X-CSRF-Token": csrf},
        json={
            "exam_id": str(exam.id),
            "title": "Session For Decline Test",
            "primary_invigilator_id": invig_id,
            "scheduled_start": start_dt.isoformat(),
            "scheduled_end": end_dt.isoformat(),
            "student_ids": [str(s.id) for s in students],
        },
    )
    assert create_res.status_code == 201
    sess_data = create_res.json()
    sess_id = sess_data["id"]

    # Invigilator logs in and declines
    invig_client = TestClient(create_app(Settings(environment="test")), raise_server_exceptions=False)
    _, invig_csrf = _login(invig_client, invig_email, INVIG_PASS)

    decline_reason = "Departmental lecture clash at the scheduled hour."
    decline_res = invig_client.post(
        f"/api/v1/group-sessions/{sess_id}/respond",
        headers={"X-CSRF-Token": invig_csrf},
        json={"action": "DECLINE", "decline_reason": decline_reason},
    )
    assert decline_res.status_code == 200
    res_data = decline_res.json()
    assert res_data["assignment_status"] == "DECLINED"
    assert res_data["decline_reason"] == decline_reason

    # Verify in DB and history
    with db.session_scope() as session:
        gs_row = session.scalar(select(DemoGroupSessionRow).where(DemoGroupSessionRow.id == UUID(sess_id)))
        assert gs_row.assignment_status == "DECLINED"
        assert gs_row.decline_reason == decline_reason

        history = session.scalars(
            select(DemoGroupSessionAssignmentHistoryRow).where(
                DemoGroupSessionAssignmentHistoryRow.group_session_id == UUID(sess_id)
            )
        ).all()
        declined_entry = next((h for h in history if h.status == "DECLINED"), None)
        assert declined_entry is not None
        assert declined_entry.decline_reason == decline_reason

    # Verify alert notification sent to admin
    outbox = EmailService.get_outbox()
    alert_email = next((e for e in outbox if "ALERT: Assignment Declined" in e.subject), None)
    assert alert_email is not None
    assert decline_reason in alert_email.text_content

    # Verify that invigilator cannot view session details after declining -> 403 ACCESS_DENIED
    declined_get = invig_client.get(f"/api/v1/group-sessions/{sess_id}")
    assert declined_get.status_code == 403
    assert declined_get.json()["code"] == "ACCESS_DENIED"


# =============================================================================
# 7. CROSS-INVIGILATOR SNOOPING & RESPOND GUARDS
# =============================================================================

def test_09_unassigned_invigilator_cannot_respond_or_snoop(app_client):
    """An unassigned invigilator cannot accept/decline or access another invigilator's session."""
    db = DatabaseManager.get_instance()
    with db.session_scope() as session:
        # Find session assigned to invig A
        gs = session.scalars(select(DemoGroupSessionRow)).first()
        sess_id = str(gs.id)
        assigned_invig_id = gs.primary_invigilator_id

        # Find invig B (different invigilator)
        other_invig = session.scalar(
            select(DemoInvigilatorRow).where(DemoInvigilatorRow.id != assigned_invig_id)
        )
        cred_b = session.scalar(
            select(InvigilatorCredentialRow).where(InvigilatorCredentialRow.invigilator_id == other_invig.id)
        )
        cred_b.status = "ACTIVE"
        cred_b.password_hash = hash_password(INVIG_PASS)
        other_email = cred_b.email

    other_client = TestClient(create_app(Settings(environment="test")), raise_server_exceptions=False)
    _, other_csrf = _login(other_client, other_email, INVIG_PASS)

    # 1. Other invigilator tries to respond -> 403 ACCESS_DENIED
    res = other_client.post(
        f"/api/v1/group-sessions/{sess_id}/respond",
        headers={"X-CSRF-Token": other_csrf},
        json={"action": "ACCEPT"},
    )
    assert res.status_code == 403
    assert res.json()["code"] == "ACCESS_DENIED"

    # 2. Other invigilator tries to view session details directly -> 403 ACCESS_DENIED
    get_res = other_client.get(f"/api/v1/group-sessions/{sess_id}")
    assert get_res.status_code == 403
    assert get_res.json()["code"] == "ACCESS_DENIED"

    # 3. In listing sessions, other invigilator does NOT see this session
    list_res = other_client.get("/api/v1/group-sessions")
    assert list_res.status_code == 200
    my_sessions = list_res.json()
    assert all(s["id"] != sess_id for s in my_sessions)


# =============================================================================
# 8. ADMIN REASSIGNMENT WORKFLOW & AUDIT TRAIL
# =============================================================================

def test_10_admin_reassignment_workflow(app_client):
    """Admin reassigns declined session to a new active invigilator; previous access revoked."""
    _, csrf = _login(app_client, ADMIN_EMAIL, ADMIN_PASSWORD)

    db = DatabaseManager.get_instance()
    with db.session_scope() as session:
        # Find the declined session
        gs = session.scalar(
            select(DemoGroupSessionRow).where(DemoGroupSessionRow.assignment_status == "DECLINED")
        )
        assert gs is not None
        sess_id = str(gs.id)
        old_invig_id = gs.primary_invigilator_id

        # Pick a new active invigilator
        new_invig = session.scalar(
            select(DemoInvigilatorRow).where(DemoInvigilatorRow.id != old_invig_id)
        )
        cred = _ensure_invig_cred(session, new_invig, status="ACTIVE", password=INVIG_PASS)
        new_invig_id = str(new_invig.id)
        new_invig_email = cred.email

    # Admin calls reassign
    reassign_res = app_client.post(
        f"/api/v1/group-sessions/{sess_id}/reassign",
        headers={"X-CSRF-Token": csrf},
        json={
            "new_invigilator_id": new_invig_id,
            "reason": "Reassigned after previous invigilator lecture clash.",
        },
    )
    assert reassign_res.status_code == 200
    updated_sess = reassign_res.json()
    assert updated_sess["primary_invigilator_id"] == new_invig_id
    assert updated_sess["assignment_status"] == "PENDING"
    assert updated_sess["decline_reason"] is None

    # Verify history audit in database
    with db.session_scope() as session:
        history = session.scalars(
            select(DemoGroupSessionAssignmentHistoryRow)
            .where(DemoGroupSessionAssignmentHistoryRow.group_session_id == UUID(sess_id))
            .order_by(DemoGroupSessionAssignmentHistoryRow.created_at.asc())
        ).all()
        # Must have at least 2 entries: previous decline and new pending assignment
        assert len(history) >= 2
        latest_entry = history[-1]
        assert latest_entry.invigilator_id == UUID(new_invig_id)
        assert latest_entry.status == "PENDING"

    # Verify notification dispatched to new invigilator
    outbox = EmailService.get_outbox()
    reassign_email = next((e for e in outbox if e.to_email == new_invig_email and "Reassigned" in e.subject), None)
    assert reassign_email is not None

    # Verify that the previous invigilator immediately loses access -> 403 ACCESS_DENIED
    with db.session_scope() as session:
        old_invig = session.scalar(select(DemoInvigilatorRow).where(DemoInvigilatorRow.id == old_invig_id))
        old_cred = _ensure_invig_cred(session, old_invig, status="ACTIVE", password=INVIG_PASS)
        old_email = old_cred.email

    old_client = TestClient(create_app(Settings(environment="test")), raise_server_exceptions=False)
    _login(old_client, old_email, INVIG_PASS)
    old_access_res = old_client.get(f"/api/v1/group-sessions/{sess_id}")
    assert old_access_res.status_code == 403
    assert old_access_res.json()["code"] == "ACCESS_DENIED"


# =============================================================================
# 9. ASSIGNMENT-BASED AUTHORIZATION HARDENING
# =============================================================================

def test_11_assignment_authorization_hardening_on_session_access(app_client):
    """Invigilator can access session ONLY if assignment is ACCEPTED (not PENDING or DECLINED)."""
    db = DatabaseManager.get_instance()
    with db.session_scope() as session:
        # Find a pending session
        pending_gs = session.scalar(
            select(DemoGroupSessionRow).where(DemoGroupSessionRow.assignment_status == "PENDING")
        )
        assert pending_gs is not None
        pending_code = pending_gs.session_code
        invig_id = pending_gs.primary_invigilator_id
        invig = session.scalar(select(DemoInvigilatorRow).where(DemoInvigilatorRow.id == invig_id))
        cred = _ensure_invig_cred(session, invig, status="ACTIVE", password=INVIG_PASS)
        invig_email = cred.email

    invig_client = TestClient(create_app(Settings(environment="test")), raise_server_exceptions=False)
    _, invig_csrf = _login(invig_client, invig_email, INVIG_PASS)

    # 1. validate_session_access raises 403 ASSIGNMENT_NOT_ACCEPTED when assignment is PENDING
    from neuroproctor.common.rbac import validate_session_access
    from neuroproctor.modules.identity.service import UserSession
    from neuroproctor.common.errors import ApiError

    user_sess = UserSession(
        session_id="test_sess_token",
        csrf_token="test_csrf",
        issuer="neuroproctor:local",
        subject=str(cred.id),
        display_name="Test Proctor",
        email=invig_email,
        authenticated_at=int(datetime.now(UTC).timestamp()),
        expires_at=int(datetime.now(UTC).timestamp()) + 3600,
        institution_id=cred.institution_id,
        role="invigilator",
    )

    with pytest.raises(ApiError) as exc_info:
        validate_session_access(pending_code, user_sess)
    assert exc_info.value.code == "ASSIGNMENT_NOT_ACCEPTED"

    # 2. Now Invigilator ACCEPTS the assignment
    accept_res = invig_client.post(
        f"/api/v1/group-sessions/{pending_code}/respond",
        headers={"X-CSRF-Token": invig_csrf},
        json={"action": "ACCEPT"},
    )
    assert accept_res.status_code == 200
    assert accept_res.json()["assignment_status"] == "ACCEPTED"

    # 3. Now validate_session_access succeeds
    access_result = validate_session_access(pending_code, user_sess)
    assert access_result["authorized"] is True
    assert access_result["session_type"] == "group"


# =============================================================================
# 10. SESSION CANCELLATION & CONFLICT RELEASE
# =============================================================================

def test_12_admin_cancels_group_session(app_client):
    """Admin cancels session; status becomes CANCELLED and scheduling conflicts are freed."""
    _, csrf = _login(app_client, ADMIN_EMAIL, ADMIN_PASSWORD)

    db = DatabaseManager.get_instance()
    with db.session_scope() as session:
        gs = session.scalars(select(DemoGroupSessionRow)).first()
        sess_id = str(gs.id)

    # Cancel session
    cancel_res = app_client.post(
        f"/api/v1/group-sessions/{sess_id}/cancel",
        headers={"X-CSRF-Token": csrf},
        json={"reason": "Inclement weather campus closure."},
    )
    assert cancel_res.status_code == 200
    assert cancel_res.json()["status"] == "CANCELLED"

    with db.session_scope() as session:
        gs_db = session.scalar(select(DemoGroupSessionRow).where(DemoGroupSessionRow.id == UUID(sess_id)))
        assert gs_db.status == "CANCELLED"


# =============================================================================
# 11. STRICT TIMING SEPARATION
# =============================================================================

def test_13_session_timing_strict_separation(app_client):
    """Scheduled timing is immutable to acceptance; actual timing remains null until live start."""
    db = DatabaseManager.get_instance()
    with db.session_scope() as session:
        all_sessions = session.scalars(select(DemoGroupSessionRow)).all()
        for s in all_sessions:
            assert s.scheduled_start is not None
            assert s.scheduled_end is not None
            assert s.duration_minutes > 0
            # Sessions not in live monitoring must have actual start and end as None
            if s.status == "SCHEDULED":
                assert s.actual_start is None
                assert s.actual_end is None


# =============================================================================
# 12. ROLE PERMISSION RESTRICTIONS
# =============================================================================

def test_14_invigilators_cannot_create_or_reassign_group_sessions(app_client):
    """Invigilators cannot create new group sessions or reassign invigilators."""
    db = DatabaseManager.get_instance()
    with db.session_scope() as session:
        invig = session.scalars(select(DemoInvigilatorRow)).first()
        cred = _ensure_invig_cred(session, invig, status="ACTIVE", password=INVIG_PASS)
        invig_email = cred.email

    invig_client = TestClient(create_app(Settings(environment="test")), raise_server_exceptions=False)
    _, invig_csrf = _login(invig_client, invig_email, INVIG_PASS)

    # Try creating session
    res = invig_client.post(
        "/api/v1/group-sessions",
        headers={"X-CSRF-Token": invig_csrf},
        json={
            "exam_id": str(uuid4()),
            "title": "Unauthorized Session",
            "primary_invigilator_id": str(uuid4()),
            "scheduled_start": datetime.now(UTC).isoformat(),
            "scheduled_end": (datetime.now(UTC) + timedelta(hours=1)).isoformat(),
            "student_ids": [str(uuid4())],
        },
    )
    assert res.status_code == 403
    assert res.json()["code"] == "ACCESS_DENIED"


# =============================================================================
# 13. PERSISTENCE ACROSS APPLICATION RESTARTS
# =============================================================================

def test_15_group_session_data_persists_across_restarts():
    """All group sessions, participants, and assignment histories persist across app instances."""
    # Create brand new app instance reading from persistent DB
    fresh_app = create_app(Settings(environment="test"))
    fresh_client = TestClient(fresh_app, raise_server_exceptions=False)

    _, csrf = _login(fresh_client, ADMIN_EMAIL, ADMIN_PASSWORD)

    res = fresh_client.get("/api/v1/group-sessions")
    assert res.status_code == 200
    sessions = res.json()
    assert len(sessions) >= 1

    # Verify participant count and assignment statuses are retained
    first_sess = sessions[0]
    assert first_sess["session_code"].startswith("GS-")
    assert first_sess["assignment_status"] in ("PENDING", "ACCEPTED", "DECLINED", "REVOKED")


# =============================================================================
# 14. STUDENT AND UNAUTHORIZED ACCESS SECURITY (PHASE 1B CLOSURE AUDIT)
# =============================================================================

def test_16_student_and_unauthorized_access_security():
    """Students and unauthorized identities cannot access examinations or group sessions."""
    from unittest.mock import MagicMock
    from neuroproctor.modules.demo_university.generator import INSTITUTION_ID
    from neuroproctor.modules.identity.models import UserSession
    from neuroproctor.modules.identity.service import IdentityService
    from neuroproctor.modules.identity.store import InMemoryIdentityStore, _key

    app = create_app(Settings(environment="test"))
    store = InMemoryIdentityStore()

    now = int(datetime.now(UTC).timestamp())
    student_session = UserSession(
        session_id="token_student_test_16",
        csrf_token="csrf_safe_student",
        issuer="https://auth.univ.edu",
        subject="std-unauth-001",
        display_name="Student Test Candidate",
        email="student.test@demo.neuroproctor.edu",
        role="student",
        authenticated_at=now - 100,
        expires_at=now + 3600,
        institution_id=INSTITUTION_ID,
    )
    store._sessions[_key("session", student_session.session_id)] = student_session

    service = IdentityService(store, MagicMock(), transaction_ttl=300, session_ttl=3600)
    app.state.identity_service = service
    client = TestClient(app, raise_server_exceptions=False)

    student_headers = {"Authorization": f"Bearer {student_session.session_id}"}

    # 1. Student identity cannot list examinations -> 403 ACCESS_DENIED
    res_exams = client.get("/api/v1/group-sessions/exams", headers=student_headers)
    assert res_exams.status_code == 403, f"Expected 403 for student exams, got {res_exams.status_code}: {res_exams.text}"
    assert res_exams.json()["code"] == "ACCESS_DENIED"

    # 2. Student identity cannot list group sessions -> 403 ACCESS_DENIED
    res_sessions = client.get("/api/v1/group-sessions", headers=student_headers)
    assert res_sessions.status_code == 403
    assert res_sessions.json()["code"] == "ACCESS_DENIED"

    # 3. Student identity cannot get group session details -> 403 ACCESS_DENIED
    res_detail = client.get(f"/api/v1/group-sessions/{uuid4()}", headers=student_headers)
    assert res_detail.status_code == 403
    assert res_detail.json()["code"] == "ACCESS_DENIED"

    # 4. Unauthenticated request to examinations -> 401 AUTHENTICATION_REQUIRED
    unauth_client = TestClient(app, raise_server_exceptions=False)
    res_unauth = unauth_client.get("/api/v1/group-sessions/exams")
    assert res_unauth.status_code == 401
    assert res_unauth.json()["code"] == "AUTHENTICATION_REQUIRED"


# =============================================================================
# 15. INVIGILATOR EXAMINATION SCOPING & METADATA REDACTION
# =============================================================================

def test_17_invigilator_examination_scoping_and_metadata_redaction(app_client):
    """Invigilators only see examinations linked to assigned sessions; metadata is redacted."""
    db = DatabaseManager.get_instance()
    with db.session_scope() as session:
        invigs = session.scalars(select(DemoInvigilatorRow).order_by(DemoInvigilatorRow.staff_number)).all()
        invig_assigned = invigs[0]
        invig_unassigned = invigs[1]

        cred_assigned = _ensure_invig_cred(session, invig_assigned, status="ACTIVE", password=INVIG_PASS)
        cred_unassigned = _ensure_invig_cred(session, invig_unassigned, status="ACTIVE", password=INVIG_PASS)

        # Create exam with sensitive administrative ruleset
        course = session.scalars(select(DemoCourseRow)).first()
        inst_id = course.institution_id
        exam = DemoExamRow(
            id=uuid4(),
            institution_id=inst_id,
            course_id=course.id,
            course_code=course.code,
            title=f"Security Scoped Exam {uuid4().hex[:6]}",
            duration_minutes=90,
            scheduled_start=datetime.now(UTC),
            scheduled_end=datetime.now(UTC) + timedelta(hours=2),
            invigilator_id=invig_assigned.id,
            invigilator_name=invig_assigned.full_name,
            status="SCHEDULED",
            ruleset={"camera_required": True, "strict_anti_cheat": True, "admin_salt": "secret_key_123"},
        )
        session.add(exam)
        session.flush()

        # Assign invig_assigned to a group session for this exam
        gs = DemoGroupSessionRow(
            id=uuid4(),
            institution_id=inst_id,
            session_code=f"GS-{secrets.token_hex(4).upper()}",
            title="Scoped Assignment Session",
            exam_id=exam.id,
            exam_title=exam.title,
            course_id=course.id,
            course_code=course.code,
            primary_invigilator_id=invig_assigned.id,
            primary_invigilator_name=invig_assigned.full_name,
            scheduled_start=datetime.now(UTC),
            scheduled_end=datetime.now(UTC) + timedelta(hours=2),
            duration_minutes=90,
            status="SCHEDULED",
            assignment_status="PENDING",
            is_demo=False,
            created_at=datetime.now(UTC),
        )
        session.add(gs)

    # 1. Assigned invigilator can list exams, but only sees their assigned exam
    assigned_client = TestClient(create_app(Settings(environment="test")), raise_server_exceptions=False)
    _login(assigned_client, cred_assigned.email, INVIG_PASS)
    res_assigned = assigned_client.get("/api/v1/group-sessions/exams")
    assert res_assigned.status_code == 200
    assigned_exams = res_assigned.json()
    exam_ids = [e["id"] for e in assigned_exams]
    assert str(exam.id) in exam_ids

    # Verify sensitive ruleset is redacted for invigilators
    matching_exam = next(e for e in assigned_exams if e["id"] == str(exam.id))
    assert matching_exam["ruleset"] == {}, "Ruleset must be redacted for invigilators"
    assert matching_exam["title"] == exam.title
    assert matching_exam["duration_minutes"] == 90

    # 2. Unassigned invigilator calling list exams does not see this exam
    unassigned_client = TestClient(create_app(Settings(environment="test")), raise_server_exceptions=False)
    _login(unassigned_client, cred_unassigned.email, INVIG_PASS)
    res_unassigned = unassigned_client.get("/api/v1/group-sessions/exams")
    assert res_unassigned.status_code == 200
    unassigned_exams = res_unassigned.json()
    assert str(exam.id) not in [e["id"] for e in unassigned_exams]

    # 3. Administrator can list all examinations with full unredacted ruleset
    admin_client = TestClient(create_app(Settings(environment="test")), raise_server_exceptions=False)
    _login(admin_client, ADMIN_EMAIL, ADMIN_PASSWORD)
    res_admin = admin_client.get("/api/v1/group-sessions/exams")
    assert res_admin.status_code == 200
    admin_exams = res_admin.json()
    admin_matching = next((e for e in admin_exams if e["id"] == str(exam.id)), None)
    assert admin_matching is not None
    assert admin_matching["ruleset"].get("admin_salt") == "secret_key_123"


# =============================================================================
# 16. SESSION INTELLIGENCE & REPORTS ASSIGNMENT STATUS GUARDS
# =============================================================================

def test_18_session_intelligence_and_reports_assignment_status_enforcement():
    """AI reports and Session QA require ACCEPTED assignment; reject unaccepted/unassigned."""
    db = DatabaseManager.get_instance()
    with db.session_scope() as session:
        invigs = session.scalars(select(DemoInvigilatorRow).order_by(DemoInvigilatorRow.staff_number)).all()
        invig = invigs[0]
        unassigned_invig = invigs[1]

        cred = _ensure_invig_cred(session, invig, status="ACTIVE", password=INVIG_PASS)
        cred_unassigned = _ensure_invig_cred(session, unassigned_invig, status="ACTIVE", password=INVIG_PASS)

        # Create a group session with PENDING status
        course = session.scalars(select(DemoCourseRow)).first()
        exam = session.scalars(select(DemoExamRow)).first()
        sess_code = f"GS-SEC-{secrets.token_hex(3).upper()}"
        gs = DemoGroupSessionRow(
            id=uuid4(),
            institution_id=course.institution_id,
            session_code=sess_code,
            title="Secured Group Session",
            exam_id=exam.id,
            exam_title=exam.title,
            course_id=course.id,
            course_code=course.code,
            primary_invigilator_id=invig.id,
            primary_invigilator_name=invig.full_name,
            scheduled_start=datetime.now(UTC),
            scheduled_end=datetime.now(UTC) + timedelta(hours=2),
            duration_minutes=90,
            status="SCHEDULED",
            assignment_status="PENDING",
            is_demo=False,
            created_at=datetime.now(UTC),
        )
        session.add(gs)

    client = TestClient(create_app(Settings(environment="test")), raise_server_exceptions=False)
    _, csrf = _login(client, cred.email, INVIG_PASS)

    # 1. PENDING assignment: access to AI report is blocked -> 403 ASSIGNMENT_NOT_ACCEPTED
    res_pending = client.post(f"/api/v1/ai/reports/generate?session_code={sess_code}")
    assert res_pending.status_code == 403
    assert res_pending.json()["code"] == "ASSIGNMENT_NOT_ACCEPTED"

    # 2. PENDING assignment: Session QA is blocked -> 403 ASSIGNMENT_NOT_ACCEPTED
    res_qa_pending = client.post(
        "/api/v1/ai/session-qa",
        json={"session_code": sess_code, "question": "Any anomalous behavior?"},
    )
    assert res_qa_pending.status_code == 403
    assert res_qa_pending.json()["code"] == "ASSIGNMENT_NOT_ACCEPTED"

    # 3. Unauthenticated request to reports -> 401 AUTHENTICATION_REQUIRED
    unauth_client = TestClient(create_app(Settings(environment="test")), raise_server_exceptions=False)
    res_unauth = unauth_client.post(f"/api/v1/ai/reports/generate?session_code={sess_code}")
    assert res_unauth.status_code == 401
    assert res_unauth.json()["code"] == "AUTHENTICATION_REQUIRED"

    # 4. Accept assignment
    accept_res = client.post(
        f"/api/v1/group-sessions/{sess_code}/respond",
        headers={"X-CSRF-Token": csrf},
        json={"action": "ACCEPT"},
    )
    assert accept_res.status_code == 200
    assert accept_res.json()["assignment_status"] == "ACCEPTED"

    # 5. ACCEPTED assignment: access to AI report succeeds -> 200
    res_accepted = client.post(f"/api/v1/ai/reports/generate?session_code={sess_code}")
    assert res_accepted.status_code == 200

    # 6. Unassigned invigilator accessing report on this session -> 403 ACCESS_DENIED
    unassigned_client = TestClient(create_app(Settings(environment="test")), raise_server_exceptions=False)
    _login(unassigned_client, cred_unassigned.email, INVIG_PASS)
    res_unassigned_rep = unassigned_client.post(f"/api/v1/ai/reports/generate?session_code={sess_code}")
    assert res_unassigned_rep.status_code == 403
    assert res_unassigned_rep.json()["code"] == "ACCESS_DENIED"


def test_group_session_lifecycle_start_finish(app_client):
    """Verify session lifecycle:
    1. Early start by invigilator before scheduled start is rejected (400 EARLY_START_PROHIBITED).
    2. Admin early start with early_start_override=True and override_reason succeeds.
    3. Session transitions to LIVE and actual_start is recorded.
    4. Concluding the session transitions to COMPLETED and actual_end is recorded.
    """
    settings = Settings(environment="test")
    db = DatabaseManager.get_instance()

    future_start = datetime.now(UTC) + timedelta(minutes=45)
    future_end = future_start + timedelta(hours=2)

    with db.session_scope() as session:
        course = session.scalar(select(DemoCourseRow))
        exam = session.scalar(select(DemoExamRow))
        invig = session.scalar(select(DemoInvigilatorRow))
        cred = _ensure_invig_cred(session, invig, status="ACTIVE")

        sess_code = f"LIFECYCLE-{secrets.token_hex(4).upper()}"
        gs = DemoGroupSessionRow(
            id=uuid4(),
            institution_id=course.institution_id,
            course_id=course.id,
            course_code=course.code,
            exam_id=exam.id,
            exam_title=exam.title,
            session_code=sess_code,
            title="Lifecycle Test Sitting",
            primary_invigilator_id=invig.id,
            primary_invigilator_name=invig.full_name,
            scheduled_start=future_start,
            scheduled_end=future_end,
            duration_minutes=90,
            status="SCHEDULED",
            assignment_status="ACCEPTED",
            is_demo=False,
            created_at=datetime.now(UTC),
        )
        session.add(gs)

    # 1. Invigilator logs in and attempts to start session early -> 400 EARLY_START_PROHIBITED
    invig_client = TestClient(create_app(settings), raise_server_exceptions=False)
    _, invig_csrf = _login(invig_client, cred.email, INVIG_PASS)

    start_early_res = invig_client.post(
        f"/api/v1/group-sessions/{sess_code}/start",
        headers={"X-CSRF-Token": invig_csrf},
        json={"early_start_override": False},
    )
    assert start_early_res.status_code == 400
    assert start_early_res.json()["code"] == "EARLY_START_PROHIBITED"

    # 2. Invigilator attempts override (blocked: ordinary invigilator cannot override early start)
    invig_override_res = invig_client.post(
        f"/api/v1/group-sessions/{sess_code}/start",
        headers={"X-CSRF-Token": invig_csrf},
        json={"early_start_override": True, "override_reason": "Invigilator trying early start"},
    )
    assert invig_override_res.status_code in (400, 403)

    # 3. Admin logs in and performs authorized early start with override_reason
    admin_client = TestClient(create_app(settings), raise_server_exceptions=False)
    _, admin_csrf = _login(admin_client, ADMIN_EMAIL, ADMIN_PASSWORD)

    admin_start_res = admin_client.post(
        f"/api/v1/group-sessions/{sess_code}/start",
        headers={"X-CSRF-Token": admin_csrf},
        json={
            "early_start_override": True,
            "override_reason": "Authorized Chief Invigilator early commencement.",
        },
    )
    assert admin_start_res.status_code == 200
    started_data = admin_start_res.json()
    assert started_data["status"] == "LIVE"
    assert started_data["actual_start"] is not None

    # 4. Finish session
    finish_res = admin_client.post(
        f"/api/v1/group-sessions/{sess_code}/finish",
        headers={"X-CSRF-Token": admin_csrf},
        json={"summary_notes": "Concluded normally."},
    )
    assert finish_res.status_code == 200
    finished_data = finish_res.json()
    assert finished_data["status"] == "COMPLETED"
    assert finished_data["actual_end"] is not None
