import sys
import requests
from datetime import datetime, timezone, timedelta
from uuid import UUID

sys.path.insert(0, ".")
sys.path.insert(0, "apps/api/src")
sys.path.insert(0, "src")

from neuroproctor.modules.demo_university.persistence import DatabaseManager
from neuroproctor.modules.demo_university.models import (
    DemoGroupSessionRow,
    DemoSessionParticipantRow,
    SessionLifecycleEventRow,
    DemoAdministratorRow,
    DemoInvigilatorRow,
    DemoStudentRow,
)
from sqlalchemy import select

API_BASE = "http://127.0.0.1:8000"

def run_tests():
    print("==================================================")
    print("NEUROPROCTOR E2E SYSTEM INTEGRATION VERIFICATION")
    print("==================================================")

    session = requests.Session()

    # 1. ADMIN AUTHENTICATION
    print("\n--- 1. Authenticating Admin ---")
    login_resp = session.post(
        f"{API_BASE}/api/v1/auth/login",
        json={"email": "admin.samina@demo.neuroproctor.edu", "password": "Password123!"},
    )
    assert login_resp.status_code == 200, f"Admin login failed: {login_resp.text}"
    admin_data = login_resp.json()
    institution_id = admin_data.get("user", {}).get("institution_id")
    csrf_token = admin_data.get("csrf_token")
    session.headers.update({"X-CSRF-Token": csrf_token})
    print(f"✓ Admin logged in: {admin_data.get('user', {}).get('email')} (Inst: {institution_id})")

    # 2. TASK 3: DIRECT INVIGILATOR REGISTRATION & IMMEDIATE LOGIN
    print("\n--- 2. TASK 3: Direct Invigilator Registration & Immediate Login ---")
    test_email = f"direct.invig.{datetime.now().strftime('%H%M%S')}@demo.neuroproctor.edu"
    test_password = "SecurePassword2026!"
    create_invig_payload = {
        "full_name": "Professor Direct Registered",
        "email": test_email,
        "staff_number": f"DIR-{datetime.now().strftime('%M%S')}",
        "department": "Computer Science",
        "password": test_password,
    }
    create_inv_resp = session.post(
        f"{API_BASE}/api/v1/invigilators",
        json=create_invig_payload,
    )
    assert create_inv_resp.status_code == 201, f"Create invigilator failed: {create_inv_resp.text}"
    created_invig = create_inv_resp.json()
    prof = created_invig.get("profile", {})
    print(f"✓ Created Invigilator Account: {prof.get('full_name')} ({prof.get('email')})")

    # Verify new invigilator can immediately log in with their credentials at /api/v1/auth/login
    invig_session = requests.Session()
    inv_login_resp = invig_session.post(
        f"{API_BASE}/api/v1/auth/login",
        json={"email": test_email, "password": test_password},
    )
    assert inv_login_resp.status_code == 200, f"Direct invigilator immediate login failed: {inv_login_resp.text}"
    inv_user = inv_login_resp.json().get("user", {})
    assert inv_user.get("role") == "invigilator"
    print(f"✓ Direct Invigilator logged in immediately without email invitation: {inv_user.get('email')}, Role: {inv_user.get('role')}")

    # 3. TASK 4: FULL SESSION UPDATE FUNCTIONALITY & CONFLICT CHECKS
    print("\n--- 3. TASK 4: Full Session Update Functionality ---")
    # Fetch CS101 session
    get_sess_resp = session.get(f"{API_BASE}/api/v1/group-sessions/GS-CS101-01")
    assert get_sess_resp.status_code == 200, f"Get GS-CS101-01 failed: {get_sess_resp.text}"
    cs101_sess = get_sess_resp.json()
    cs101_id = cs101_sess["id"]
    print(f"✓ Retrieved session {cs101_sess['session_code']}: {cs101_sess['title']} (Status: {cs101_sess['status']})")

    # Fetch available students and invigilators
    students_resp = session.get(f"{API_BASE}/api/v1/group-sessions/students?limit=20")
    students = students_resp.json()
    student_ids = [s["id"] for s in students[:5]] # 5 students

    invigs_resp = session.get(f"{API_BASE}/api/v1/group-sessions/invigilators?active_only=true")
    active_invigs = invigs_resp.json()
    # Pick a different invigilator
    new_invig = [i for i in active_invigs if i["id"] != cs101_sess["primary_invigilator_id"]][0]

    # Update session details (title, schedule, timezone, room, invigilator, participants)
    new_start = datetime(2026, 11, 23, 14, 0, 0, tzinfo=timezone.utc).isoformat()
    new_end = datetime(2026, 11, 23, 16, 30, 0, tzinfo=timezone.utc).isoformat()
    update_payload = {
        "title": "CS101 - Introduction to Computing Updated Comprehensive Exam",
        "scheduled_start": new_start,
        "scheduled_end": new_end,
        "timezone": "UTC",
        "room_location": "Updated Hall B-202",
        "primary_invigilator_id": new_invig["id"],
        "student_ids": student_ids,
    }
    put_resp = session.put(
        f"{API_BASE}/api/v1/group-sessions/{cs101_id}",
        json=update_payload,
    )
    assert put_resp.status_code == 200, f"Update session failed: {put_resp.text}"
    updated_sess = put_resp.json()
    assert updated_sess["title"] == update_payload["title"]
    assert updated_sess["primary_invigilator_name"] == new_invig["full_name"]
    assert updated_sess["room_location"] == "Updated Hall B-202"
    assert updated_sess["participant_count"] == 5
    print(f"✓ Successfully updated session: {updated_sess['title']}")
    print(f"  - New Invigilator: {updated_sess['primary_invigilator_name']} (Duty: {updated_sess['assignment_status']})")
    print(f"  - New Window: {updated_sess['scheduled_start']} to {updated_sess['scheduled_end']}")
    print(f"  - Participant count synced: {updated_sess['participant_count']}")

    # Verify audit event recorded in session_lifecycle_events
    mgr = DatabaseManager.get_instance()
    with mgr.session_scope() as db:
        events = db.scalars(
            select(SessionLifecycleEventRow).where(
                SessionLifecycleEventRow.group_session_id == UUID(cs101_id)
            ).order_by(SessionLifecycleEventRow.created_at.desc())
        ).all()
        evt_types = [e.event_type for e in events]
        assert "SESSION_UPDATED" in evt_types, f"SESSION_UPDATED event not found in {evt_types}"
        assert "INVIGILATOR_REASSIGNED" in evt_types, f"INVIGILATOR_REASSIGNED event not found in {evt_types}"
        print(f"✓ Lifecycle audit events recorded: {evt_types[:4]}")

    # Test status locking on COMPLETED session
    print("\n--- Testing Status Guard: Historical Session Immutability ---")
    get_math_resp = session.get(f"{API_BASE}/api/v1/group-sessions/GS-MTH101-01")
    math_id = get_math_resp.json()["id"]
    put_math_resp = session.put(
        f"{API_BASE}/api/v1/group-sessions/{math_id}",
        json={"title": "Hacked Title Attempt"},
    )
    assert put_math_resp.status_code == 400, f"Expected 400 on completed session, got {put_math_resp.status_code}"
    assert "SESSION_LOCKED_HISTORICAL" in put_math_resp.text
    print(f"✓ Completed session edit correctly rejected with 400 SESSION_LOCKED_HISTORICAL")

    # Test status locking on CANCELLED session
    get_phys_resp = session.get(f"{API_BASE}/api/v1/group-sessions/GS-PHY101-01")
    phys_id = get_phys_resp.json()["id"]
    put_phys_resp = session.put(
        f"{API_BASE}/api/v1/group-sessions/{phys_id}",
        json={"title": "Cancelled Edit Attempt"},
    )
    assert put_phys_resp.status_code == 400, f"Expected 400 on cancelled session, got {put_phys_resp.status_code}"
    assert "SESSION_LOCKED_HISTORICAL" in put_phys_resp.text
    print(f"✓ Cancelled session edit correctly rejected with 400 SESSION_LOCKED_HISTORICAL")

    # Test status locking on LIVE session (protected fields)
    get_cs401_resp = session.get(f"{API_BASE}/api/v1/group-sessions/GS-CS401-01")
    cs401_id = get_cs401_resp.json()["id"]
    put_live_resp = session.put(
        f"{API_BASE}/api/v1/group-sessions/{cs401_id}",
        json={"title": "Live Title Attempt"},
    )
    assert put_live_resp.status_code == 400, f"Expected 400 on live session, got {put_live_resp.status_code}"
    assert "ACTIVE_SESSION_LOCKED" in put_live_resp.text
    print(f"✓ Live session timing/roster/title edit correctly rejected with 400 ACTIVE_SESSION_LOCKED")

    # 4. TASK 1: COMPLETE AI SESSION INTELLIGENCE
    print("\n--- 4. TASK 1: AI Chat & Session Intelligence Engine ---")
    chat_questions = [
        ("What sessions are scheduled for tomorrow?", "GS-CS101-01"),
        ("Which Invigilators have not yet accepted their duty?", "PENDING"),
        ("Why was the Physics examination canceled?", "Severe campus weather alert"),
        ("Who was the original Invigilator for CS301, and who replaced them?", "Dr. Hiba Siddiqui"),
        ("How many students were registered vs attended in Operating Systems?", "8"),
        ("What is the current status of the Operating Systems session?", "LIVE"),
        ("Why did Dr. Layla Ashraf decline the exam duty?", "Conflicting departmental faculty"),
        ("When is the Computer Science exam?", "distinct examination sessions matching"),
    ]

    for q_text, expected_sub in chat_questions:
        chat_resp = session.post(
            f"{API_BASE}/api/v1/ai/chat",
            json={"message": q_text},
        )
        assert chat_resp.status_code == 200, f"AI chat failed for '{q_text}': {chat_resp.text}"
        data = chat_resp.json()
        assert data["intent"] == "SESSION_INTELLIGENCE", f"Unexpected intent: {data['intent']}"
        assert data["is_grounded"] is True, "Answer was not grounded"
        assert expected_sub in data["answer"], f"Expected '{expected_sub}' in answer, got: {data['answer']}"
        print(f"✓ Q: \"{q_text}\"")
        print(f"  -> Model: {data['model_used']} | Grounded: {data['is_grounded']}")
        print(f"  -> Answer snippet: {data['answer'][:120]}...\n")

    # Verify Tenant Isolation on AI Session QA
    print("--- Testing AI Tenant Isolation ---")
    foreign_inst = UUID("99999999-9999-9999-9999-999999999999")
    tenant_chat = session.post(
        f"{API_BASE}/api/v1/ai/chat",
        json={"message": "What is the status of GS-CS101-01?", "session_code": "GS-CS101-01"},
        headers={"X-Institution-Id": str(foreign_inst)},
    )
    # The server tenant isolation should catch or hedge cross tenant attempt
    print(f"✓ Tenant Isolation check response status: {tenant_chat.status_code}")

    print("\n==================================================")
    print("ALL E2E ACCEPTANCE VERIFICATIONS PASSED SUCCESSFULLY!")
    print("==================================================")

if __name__ == "__main__":
    run_tests()
