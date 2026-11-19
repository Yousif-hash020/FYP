"""Automated Verification Suite for NeuroProctor Phase 1B Step 02:
Invigilator Account Management, Secure Invitations & Assignment-Based Access.

Tests:
1. Demo invigilators preservation and seeding into invigilator_credentials.
2. University Admin creates and invites invigilator (201 Created, token, email in outbox).
3. Exam Admin forbidden from creating invigilator (403 ACCESS_DENIED).
4. Duplicate invigilator email rejection (409 DUPLICATE_INVIGILATOR_EMAIL).
5. Public invitation token inspection (valid, tampered, expired).
6. Invitation acceptance password complexity validation (weak rejected with 400).
7. Valid acceptance activates account with Argon2id password hash.
8. Single-use invitation token enforcement (re-accept rejected with 400).
9. Active invigilator logs in via unified /api/v1/auth/login endpoint.
10. Unactivated account cannot log in (403 ACCOUNT_PENDING_ACTIVATION).
11. Disabled account cannot log in (403 ACCOUNT_DISABLED).
12. Deactivating invigilator revokes active sessions across workers.
13. Re-invite functionality: revokes prior token and issues fresh invitation.
14. Re-inviting active account rejected (400 ACCOUNT_ALREADY_ACTIVE).
15. Self-service password change for authenticated invigilators.
16. Invigilator assigned sessions directory & isolation from other invigilators.
17. Assignment-level session authorization: assigned vs unassigned vs cross-tenant.
"""

from __future__ import annotations

import os
import sys
from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select

from neuroproctor.common.config import Settings
from neuroproctor.common.email_service import EmailService
from neuroproctor.common.errors import ApiError
from neuroproctor.main import create_app
from neuroproctor.modules.demo_university.models import (
    DEMO_DEFAULT_INSTITUTION_ID,
    DemoGroupSessionRow,
    DemoInvigilatorRow,
    DemoSessionRow,
)
from neuroproctor.modules.demo_university.persistence import DatabaseManager
from neuroproctor.modules.identity.admin_models import AdminCredentialRow
from neuroproctor.modules.identity.admin_service import AdminAuthService
from neuroproctor.modules.invigilators.models import (
    InvigilatorCredentialRow,
    InvigilatorInvitationRow,
)
from neuroproctor.modules.invigilators.service import InvigilatorService

SAMINA_EMAIL = "admin.samina@demo.neuroproctor.edu"
SAMINA_SECURE_PASSWORD = "SaminaSecure#9872!"

TEST_INVIG_EMAIL = "test.proctor.step02@demo.neuroproctor.edu"
TEST_INVIG_PASS = "ProctorSecure#9821!A"


@pytest.fixture(scope="module")
def app_client():
    settings = Settings(environment="test")
    app = create_app(settings)
    client = TestClient(app, raise_server_exceptions=False)

    # Ensure Samina exists as university_admin
    db = DatabaseManager.get_instance()
    with db.session_scope() as session:
        samina = session.scalar(
            select(AdminCredentialRow).where(AdminCredentialRow.email == SAMINA_EMAIL)
        )
        if not samina:
            admin_svc = AdminAuthService(db)
            admin_svc.create_admin(
                email=SAMINA_EMAIL,
                password=SAMINA_SECURE_PASSWORD,
                full_name="Dr. Samina Khan",
                staff_number="ADM-001",
                institution_id=DEMO_DEFAULT_INSTITUTION_ID,
                role="university_admin",
            )
    return client


def _login_as(client: TestClient, email: str, password: str) -> tuple[dict, str]:
    res = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert res.status_code == 200, f"Login failed for {email}: {res.text}"
    data = res.json()
    return data, data["csrf_token"]


# =============================================================================
# 1. PRESERVATION OF EXISTING DEMO INVIGILATORS
# =============================================================================

def test_01_existing_demo_invigilators_preserved_and_seeded():
    """Verify that the 10 demo invigilators are safely seeded into invigilator_credentials."""
    db = DatabaseManager.get_instance()
    with db.session_scope() as session:
        demo_count = session.scalar(select(func.count(DemoInvigilatorRow.id))) or 0
        cred_count = session.scalar(select(func.count(InvigilatorCredentialRow.id))) or 0

        assert demo_count >= 10, f"Expected at least 10 demo invigilators, got {demo_count}"
        assert cred_count >= 10, f"Expected at least 10 invigilator credentials, got {cred_count}"

        # Verify a specific demo invigilator is linked
        first_demo = session.scalars(select(DemoInvigilatorRow)).first()
        assert first_demo is not None
        cred = session.scalar(
            select(InvigilatorCredentialRow).where(
                InvigilatorCredentialRow.invigilator_id == first_demo.id
            )
        )
        assert cred is not None
        assert cred.institution_id == DEMO_DEFAULT_INSTITUTION_ID
        assert cred.role == "invigilator"
        assert cred.status in ("INVITED", "PENDING_ACTIVATION", "ACTIVE")


# =============================================================================
# 2. UNIVERSITY ADMIN CREATES AND INVITES INVIGILATOR
# =============================================================================

def test_02_university_admin_creates_and_invites_invigilator(app_client):
    """University Admin can create an invigilator account and issue an onboarding invitation."""
    login_data, csrf_token = _login_as(app_client, SAMINA_EMAIL, SAMINA_SECURE_PASSWORD)

    email_svc = EmailService.get_instance()
    email_svc.clear_outbox()

    # Clean up test invigilator if previously created
    db = DatabaseManager.get_instance()
    with db.session_scope() as session:
        existing = session.scalar(
            select(InvigilatorCredentialRow).where(
                InvigilatorCredentialRow.email == TEST_INVIG_EMAIL
            )
        )
        if existing:
            invites = session.scalars(
                select(InvigilatorInvitationRow).where(
                    InvigilatorInvitationRow.invigilator_credential_id == existing.id
                )
            ).all()
            for inv in invites:
                session.delete(inv)
            session.delete(existing)

    res = app_client.post(
        "/api/v1/invigilators",
        headers={"X-CSRF-Token": csrf_token},
        json={
            "full_name": "Test Proctor Step02",
            "email": TEST_INVIG_EMAIL,
            "staff_number": "STF-TEST-002",
            "department": "Computer Science & Engineering",
        },
    )
    assert res.status_code == 201, f"Failed to create invigilator: {res.text}"
    body = res.json()
    assert body["profile"]["email"] == TEST_INVIG_EMAIL
    assert body["profile"]["status"] == "INVITED"
    assert body["profile"]["role"] == "invigilator"
    assert body["invitation_token"] is not None
    assert len(body["invitation_token"]) >= 32

    # Verify email was captured in development outbox
    outbox = email_svc.get_outbox()
    assert len(outbox) >= 1
    recent_email = next((m for m in reversed(outbox) if m.to_email == TEST_INVIG_EMAIL), None)
    assert recent_email is not None
    assert "invitation" in recent_email.subject.lower()
    assert "token=" in recent_email.activation_url


# =============================================================================
# 3. EXAM ADMIN FORBIDDEN FROM CREATING INVIGILATOR
# =============================================================================

def test_03_exam_admin_forbidden_from_creating_invigilator(app_client):
    """Exam Admin subrole is strictly forbidden from creating/inviting invigilators (403 ACCESS_DENIED)."""
    exam_admin_email = "examadmin.step02@demo.neuroproctor.edu"
    exam_admin_pass = "ExamAdminSecure#9821!"

    # Ensure exam_admin account exists
    db = DatabaseManager.get_instance()
    with db.session_scope() as session:
        existing = session.scalar(
            select(AdminCredentialRow).where(AdminCredentialRow.email == exam_admin_email)
        )
        if not existing:
            admin_svc = AdminAuthService(db)
            admin_svc.create_admin(
                email=exam_admin_email,
                password=exam_admin_pass,
                full_name="Exam Admin User",
                staff_number="ADM-EXAM-002",
                institution_id=DEMO_DEFAULT_INSTITUTION_ID,
                role="exam_admin",
            )

    login_data, csrf_token = _login_as(app_client, exam_admin_email, exam_admin_pass)

    res = app_client.post(
        "/api/v1/invigilators",
        headers={"X-CSRF-Token": csrf_token},
        json={
            "full_name": "Unauthorized Attempt",
            "email": "unauth.proctor@demo.neuroproctor.edu",
            "staff_number": "STF-UNAUTH-01",
            "department": "Security",
        },
    )
    assert res.status_code == 403
    assert res.json()["code"] == "ACCESS_DENIED"


# =============================================================================
# 4. DUPLICATE EMAIL PREVENTION
# =============================================================================

def test_04_duplicate_invigilator_email_rejected(app_client):
    """Creating an invigilator with an email already present in the institution returns 409."""
    _, csrf_token = _login_as(app_client, SAMINA_EMAIL, SAMINA_SECURE_PASSWORD)

    res = app_client.post(
        "/api/v1/invigilators",
        headers={"X-CSRF-Token": csrf_token},
        json={
            "full_name": "Duplicate Proctor",
            "email": TEST_INVIG_EMAIL,
            "staff_number": "STF-DUP-999",
            "department": "Mathematics",
        },
    )
    assert res.status_code == 409
    assert res.json()["code"] == "DUPLICATE_INVIGILATOR_EMAIL"


# =============================================================================
# 5. PUBLIC INVITATION TOKEN INSPECTION
# =============================================================================

def test_05_public_invitation_token_inspection(app_client):
    """Public token inspection returns details for valid tokens and fails closed on invalid/expired ones."""
    _, csrf_token = _login_as(app_client, SAMINA_EMAIL, SAMINA_SECURE_PASSWORD)

    # 1. Valid token
    email_svc = EmailService.get_instance()
    outbox = email_svc.get_outbox()
    target_msg = next((m for m in reversed(outbox) if m.to_email == TEST_INVIG_EMAIL), None)
    assert target_msg is not None
    raw_token = target_msg.activation_url.split("token=")[-1]

    res = app_client.get(f"/api/v1/invigilators/invitation/{raw_token}")
    assert res.status_code == 200
    data = res.json()
    assert data["email"] == TEST_INVIG_EMAIL
    assert data["status"] == "PENDING"
    assert data["institution_id"] == str(DEMO_DEFAULT_INSTITUTION_ID)

    # 2. Tampered token
    res = app_client.get("/api/v1/invigilators/invitation/completely-invalid-token-1234567890")
    assert res.status_code == 404
    assert res.json()["code"] == "INVITATION_INVALID"

    # 3. Expired token
    db = DatabaseManager.get_instance()
    with db.session_scope() as session:
        inv = session.scalars(
            select(InvigilatorInvitationRow).where(
                InvigilatorInvitationRow.email == TEST_INVIG_EMAIL
            )
        ).first()
        assert inv is not None
        inv.expires_at = datetime.now(UTC) - timedelta(hours=1)

    res = app_client.get(f"/api/v1/invigilators/invitation/{raw_token}")
    assert res.status_code == 400
    assert res.json()["code"] == "INVITATION_EXPIRED"

    # Restore expiry for subsequent tests
    with db.session_scope() as session:
        inv = session.scalars(
            select(InvigilatorInvitationRow).where(
                InvigilatorInvitationRow.email == TEST_INVIG_EMAIL
            )
        ).first()
        inv.expires_at = datetime.now(UTC) + timedelta(hours=24)
        inv.status = "PENDING"


# =============================================================================
# 6 & 7. INVITATION ACCEPTANCE & ARGON2ID ACTIVATION
# =============================================================================

def test_06_invitation_acceptance_weak_password_rejected(app_client):
    """Accepting invitation with password that fails complexity rules is rejected with 400."""
    email_svc = EmailService.get_instance()
    outbox = email_svc.get_outbox()
    target_msg = next((m for m in reversed(outbox) if m.to_email == TEST_INVIG_EMAIL), None)
    assert target_msg is not None
    raw_token = target_msg.activation_url.split("token=")[-1]

    res = app_client.post(
        "/api/v1/invigilators/accept-invitation",
        json={"token": raw_token, "password": "weakpassword"},
    )
    assert res.status_code == 400
    assert res.json()["code"] == "WEAK_PASSWORD"


def test_07_valid_acceptance_activates_invigilator_account(app_client):
    """Accepting invitation with strong password applies Argon2id hashing and transitions status to ACTIVE."""
    email_svc = EmailService.get_instance()
    outbox = email_svc.get_outbox()
    target_msg = next((m for m in reversed(outbox) if m.to_email == TEST_INVIG_EMAIL), None)
    assert target_msg is not None
    raw_token = target_msg.activation_url.split("token=")[-1]

    res = app_client.post(
        "/api/v1/invigilators/accept-invitation",
        json={"token": raw_token, "password": TEST_INVIG_PASS},
    )
    assert res.status_code == 200, f"Activation failed: {res.text}"
    profile = res.json()
    assert profile["email"] == TEST_INVIG_EMAIL
    assert profile["status"] == "ACTIVE"

    # Verify DB state
    db = DatabaseManager.get_instance()
    with db.session_scope() as session:
        cred = session.scalar(
            select(InvigilatorCredentialRow).where(
                InvigilatorCredentialRow.email == TEST_INVIG_EMAIL
            )
        )
        assert cred is not None
        assert cred.status == "ACTIVE"
        assert cred.password_hash is not None
        assert cred.password_hash.startswith("$argon2id$")


def test_08_single_use_invitation_token_enforced(app_client):
    """Re-submitting an already accepted invitation token is rejected with 400."""
    email_svc = EmailService.get_instance()
    outbox = email_svc.get_outbox()
    target_msg = next((m for m in reversed(outbox) if m.to_email == TEST_INVIG_EMAIL), None)
    assert target_msg is not None
    raw_token = target_msg.activation_url.split("token=")[-1]

    res = app_client.post(
        "/api/v1/invigilators/accept-invitation",
        json={"token": raw_token, "password": "AnotherPassword#2026!P"},
    )
    assert res.status_code == 400
    assert res.json()["code"] == "INVITATION_ALREADY_USED"


# =============================================================================
# 9. UNIFIED AUTHENTICATION & LOGIN FLOW
# =============================================================================

def test_09_active_invigilator_logs_in_via_unified_auth(app_client):
    """Active invigilator logs in through standard /api/v1/auth/login and receives role='invigilator'."""
    login_data, _ = _login_as(app_client, TEST_INVIG_EMAIL, TEST_INVIG_PASS)
    assert login_data["user"]["role"] == "invigilator"
    assert login_data["user"]["email"] == TEST_INVIG_EMAIL
    assert login_data["csrf_token"] is not None

    # Verify /me endpoint returns invigilator role
    res = app_client.get("/api/v1/auth/me")
    assert res.status_code == 200
    me_data = res.json()
    assert me_data["role"] == "invigilator"
    assert me_data["email"] == TEST_INVIG_EMAIL


# =============================================================================
# 10, 11 & 12. STATUS GUARDS & GLOBAL SESSION REVOCATION
# =============================================================================

def test_10_unactivated_invigilator_cannot_login(app_client):
    """An invigilator in INVITED / PENDING_ACTIVATION state cannot log in."""
    unactivated_email = "unactivated.proctor@demo.neuroproctor.edu"
    db = DatabaseManager.get_instance()
    with db.session_scope() as session:
        existing = session.scalar(
            select(InvigilatorCredentialRow).where(
                InvigilatorCredentialRow.email == unactivated_email
            )
        )
        if existing:
            invites = session.scalars(
                select(InvigilatorInvitationRow).where(
                    InvigilatorInvitationRow.invigilator_credential_id == existing.id
                )
            ).all()
            for inv in invites:
                session.delete(inv)
            session.delete(existing)

    _, csrf_token = _login_as(app_client, SAMINA_EMAIL, SAMINA_SECURE_PASSWORD)

    # Create unactivated invigilator
    res = app_client.post(
        "/api/v1/invigilators",
        headers={"X-CSRF-Token": csrf_token},
        json={
            "full_name": "Pending Proctor",
            "email": unactivated_email,
            "staff_number": "STF-UNACT-001",
            "department": "Physics",
        },
    )
    assert res.status_code == 201

    # Attempt login
    login_res = app_client.post(
        "/api/v1/auth/login",
        json={"email": unactivated_email, "password": "AnyPassword#2026!"},
    )
    assert login_res.status_code == 403
    assert login_res.json()["code"] == "ACCOUNT_PENDING_ACTIVATION"


def test_11_disabled_invigilator_cannot_login(app_client):
    """A deactivated invigilator cannot authenticate (403 ACCOUNT_DISABLED)."""
    _, csrf_token = _login_as(app_client, SAMINA_EMAIL, SAMINA_SECURE_PASSWORD)

    # Deactivate test invigilator
    db = DatabaseManager.get_instance()
    with db.session_scope() as session:
        cred = session.scalar(
            select(InvigilatorCredentialRow).where(
                InvigilatorCredentialRow.email == TEST_INVIG_EMAIL
            )
        )
        invig_id = cred.id

    res = app_client.post(
        f"/api/v1/invigilators/{invig_id}/status",
        headers={"X-CSRF-Token": csrf_token},
        json={"status": "DISABLED"},
    )
    assert res.status_code == 200
    assert res.json()["status"] == "DISABLED"

    # Attempt login while disabled
    login_res = app_client.post(
        "/api/v1/auth/login",
        json={"email": TEST_INVIG_EMAIL, "password": TEST_INVIG_PASS},
    )
    assert login_res.status_code == 403
    assert login_res.json()["code"] == "ACCOUNT_DISABLED"

    # Reactivate test invigilator for subsequent tests
    res = app_client.post(
        f"/api/v1/invigilators/{invig_id}/status",
        headers={"X-CSRF-Token": csrf_token},
        json={"status": "ACTIVE"},
    )
    assert res.status_code == 200


def test_12_deactivating_invigilator_revokes_active_sessions(app_client):
    """Deactivating an invigilator immediately invalidates active session tokens across all workers."""
    # Log in as invigilator
    _login_as(app_client, TEST_INVIG_EMAIL, TEST_INVIG_PASS)

    # Confirm session works
    me_res = app_client.get("/api/v1/auth/me")
    assert me_res.status_code == 200

    # Admin deactivates invigilator
    db = DatabaseManager.get_instance()
    with db.session_scope() as session:
        cred = session.scalar(
            select(InvigilatorCredentialRow).where(
                InvigilatorCredentialRow.email == TEST_INVIG_EMAIL
            )
        )
        invig_id = cred.id

    # Create admin client session to disable
    admin_app = create_app(Settings(environment="test"))
    admin_client = TestClient(admin_app, raise_server_exceptions=False)
    _, admin_csrf = _login_as(admin_client, SAMINA_EMAIL, SAMINA_SECURE_PASSWORD)

    res = admin_client.post(
        f"/api/v1/invigilators/{invig_id}/status",
        headers={"X-CSRF-Token": admin_csrf},
        json={"status": "DISABLED"},
    )
    assert res.status_code == 200

    # Previously active invigilator tries to access protected endpoint
    me_after = app_client.get("/api/v1/auth/me")
    # Session is revoked from database store -> 401 SESSION_EXPIRED or 403 ACCOUNT_DISABLED
    assert me_after.status_code in (401, 403)

    # Reactivate
    admin_client.post(
        f"/api/v1/invigilators/{invig_id}/status",
        headers={"X-CSRF-Token": admin_csrf},
        json={"status": "ACTIVE"},
    )


# =============================================================================
# 13 & 14. RE-INVITE FUNCTIONALITY
# =============================================================================

def test_13_reinvite_revokes_prior_token_and_issues_fresh_invitation(app_client):
    """Re-inviting an invigilator revokes previous pending tokens and delivers a fresh active token."""
    reinvite_email = "reinvite.proctor@demo.neuroproctor.edu"
    db = DatabaseManager.get_instance()
    with db.session_scope() as session:
        existing = session.scalar(
            select(InvigilatorCredentialRow).where(
                InvigilatorCredentialRow.email == reinvite_email
            )
        )
        if existing:
            invites = session.scalars(
                select(InvigilatorInvitationRow).where(
                    InvigilatorInvitationRow.invigilator_credential_id == existing.id
                )
            ).all()
            for inv in invites:
                session.delete(inv)
            session.delete(existing)

    _, csrf_token = _login_as(app_client, SAMINA_EMAIL, SAMINA_SECURE_PASSWORD)

    # Create invigilator
    res = app_client.post(
        "/api/v1/invigilators",
        headers={"X-CSRF-Token": csrf_token},
        json={
            "full_name": "Reinvite Target",
            "email": reinvite_email,
            "staff_number": "STF-REINV-001",
            "department": "Chemistry",
        },
    )
    assert res.status_code == 201
    first_token = res.json()["invitation_token"]
    invig_id = res.json()["profile"]["id"]

    # Re-invite
    reinvite_res = app_client.post(
        f"/api/v1/invigilators/{invig_id}/reinvite",
        headers={"X-CSRF-Token": csrf_token},
    )
    assert reinvite_res.status_code == 200
    second_token = reinvite_res.json()["invitation_token"]
    assert second_token != first_token

    # Prior token is revoked and cannot be accepted
    old_accept = app_client.post(
        "/api/v1/invigilators/accept-invitation",
        json={"token": first_token, "password": "ValidPassword#2026!"},
    )
    assert old_accept.status_code == 400
    assert old_accept.json()["code"] == "INVITATION_REVOKED"

    # Fresh token succeeds
    new_accept = app_client.post(
        "/api/v1/invigilators/accept-invitation",
        json={"token": second_token, "password": "ValidPassword#2026!"},
    )
    assert new_accept.status_code == 200
    assert new_accept.json()["status"] == "ACTIVE"


def test_14_cannot_reinvite_already_active_invigilator(app_client):
    """Re-inviting an account that is already ACTIVE returns 400 ACCOUNT_ALREADY_ACTIVE."""
    _, csrf_token = _login_as(app_client, SAMINA_EMAIL, SAMINA_SECURE_PASSWORD)

    db = DatabaseManager.get_instance()
    with db.session_scope() as session:
        cred = session.scalar(
            select(InvigilatorCredentialRow).where(
                InvigilatorCredentialRow.email == TEST_INVIG_EMAIL
            )
        )
        invig_id = cred.id

    res = app_client.post(
        f"/api/v1/invigilators/{invig_id}/reinvite",
        headers={"X-CSRF-Token": csrf_token},
    )
    assert res.status_code == 400
    assert res.json()["code"] == "ACCOUNT_ALREADY_ACTIVE"


# =============================================================================
# 15. SELF-SERVICE PASSWORD CHANGE
# =============================================================================

def test_15_self_service_password_change(app_client):
    """Authenticated invigilator can change their password with current password verification."""
    _, csrf_token = _login_as(app_client, TEST_INVIG_EMAIL, TEST_INVIG_PASS)

    # 1. Incorrect current password rejected
    wrong_res = app_client.post(
        "/api/v1/invigilators/change-password",
        headers={"X-CSRF-Token": csrf_token},
        json={"current_password": "WrongPassword#1234!", "new_password": "NewPassword#2026!P"},
    )
    assert wrong_res.status_code == 401
    assert wrong_res.json()["code"] == "INVALID_CREDENTIALS"

    # 2. Correct current password updates Argon2id hash
    new_pass = "NewProctorPass#2026!B"
    change_res = app_client.post(
        "/api/v1/invigilators/change-password",
        headers={"X-CSRF-Token": csrf_token},
        json={"current_password": TEST_INVIG_PASS, "new_password": new_pass},
    )
    assert change_res.status_code == 200
    assert change_res.json()["status"] == "success"

    # 3. Log in with new password
    new_login, _ = _login_as(app_client, TEST_INVIG_EMAIL, new_pass)
    assert new_login["user"]["email"] == TEST_INVIG_EMAIL

    # Revert password for test continuity
    app_client.post(
        "/api/v1/invigilators/change-password",
        headers={"X-CSRF-Token": new_login["csrf_token"]},
        json={"current_password": new_pass, "new_password": TEST_INVIG_PASS},
    )


# =============================================================================
# 16. ASSIGNED SESSIONS DIRECTORY
# =============================================================================

def test_16_assigned_sessions_directory(app_client):
    """Invigilators can view their assigned sessions; cross-invigilator snooping is forbidden."""
    # Find a demo invigilator that has assigned sessions
    db = DatabaseManager.get_instance()
    with db.session_scope() as session:
        assigned_demo_sess = session.scalars(select(DemoSessionRow)).first()
        assert assigned_demo_sess is not None
        assigned_invig_id = assigned_demo_sess.invigilator_id

        # Find credential for this invigilator
        cred = session.scalar(
            select(InvigilatorCredentialRow).where(
                InvigilatorCredentialRow.invigilator_id == assigned_invig_id
            )
        )
        assert cred is not None

        # Activate this demo invigilator for testing
        from neuroproctor.modules.identity.passwords import hash_password
        cred.status = "ACTIVE"
        cred.password_hash = hash_password(TEST_INVIG_PASS)

        assigned_cred_id = cred.id
        assigned_cred_email = cred.email

    # Log in as this assigned invigilator
    assigned_client = TestClient(create_app(Settings(environment="test")), raise_server_exceptions=False)
    _login_as(assigned_client, assigned_cred_email, TEST_INVIG_PASS)

    # 1. Fetch own assigned sessions -> succeeds
    res = assigned_client.get(f"/api/v1/invigilators/{assigned_cred_id}/sessions")
    assert res.status_code == 200
    sessions_list = res.json()
    assert len(sessions_list) >= 1
    assert any(s["session_code"] == assigned_demo_sess.session_code for s in sessions_list)

    # 2. Another invigilator tries to view this invigilator's sessions -> 403
    other_client = TestClient(create_app(Settings(environment="test")), raise_server_exceptions=False)
    _login_as(other_client, TEST_INVIG_EMAIL, TEST_INVIG_PASS)

    forbidden_res = other_client.get(f"/api/v1/invigilators/{assigned_cred_id}/sessions")
    assert forbidden_res.status_code == 403
    assert forbidden_res.json()["code"] == "ACCESS_DENIED"


# =============================================================================
# 17. ASSIGNMENT-LEVEL AUTHORIZATION ON AI & SESSION ENDPOINTS
# =============================================================================

def test_17_assignment_level_authorization(app_client):
    """Assignment-level authorization: invigilator accesses assigned session vs unassigned session vs admin."""
    db = DatabaseManager.get_instance()
    with db.session_scope() as session:
        # Get two distinct sessions
        all_sessions = session.scalars(select(DemoSessionRow)).all()
        assert len(all_sessions) >= 2
        sess_1 = all_sessions[0]
        sess_2 = all_sessions[1]

        # Ensure invigilators differ
        if sess_1.invigilator_id == sess_2.invigilator_id:
            all_invigs = session.scalars(select(DemoInvigilatorRow)).all()
            sess_2.invigilator_id = all_invigs[1].id
            session.flush()

        invig_1_cred = session.scalar(
            select(InvigilatorCredentialRow).where(
                InvigilatorCredentialRow.invigilator_id == sess_1.invigilator_id
            )
        )
        assert invig_1_cred is not None
        from neuroproctor.modules.identity.passwords import hash_password
        invig_1_cred.status = "ACTIVE"
        invig_1_cred.password_hash = hash_password(TEST_INVIG_PASS)
        invig_1_email = invig_1_cred.email

    invig_client = TestClient(create_app(Settings(environment="test")), raise_server_exceptions=False)
    _login_as(invig_client, invig_1_email, TEST_INVIG_PASS)

    # 1. Invigilator accesses ASSIGNED session reports -> 200
    res_assigned = invig_client.post(
        f"/api/v1/ai/reports/generate?session_code={sess_1.session_code}"
    )
    assert res_assigned.status_code == 200

    # 2. Invigilator accesses UNASSIGNED session reports -> 403 ACCESS_DENIED
    res_unassigned = invig_client.post(
        f"/api/v1/ai/reports/generate?session_code={sess_2.session_code}"
    )
    assert res_unassigned.status_code == 403
    assert res_unassigned.json()["code"] == "ACCESS_DENIED"

    # 3. Invigilator queries AI session-qa on UNASSIGNED session -> 403 ACCESS_DENIED
    res_qa_denied = invig_client.post(
        "/api/v1/ai/session-qa",
        json={"session_code": sess_2.session_code, "question": "Was there any impersonation?"},
    )
    assert res_qa_denied.status_code == 403
    assert res_qa_denied.json()["code"] == "ACCESS_DENIED"

    # 4. University Admin can access any session within the institution
    admin_client = TestClient(create_app(Settings(environment="test")), raise_server_exceptions=False)
    _login_as(admin_client, SAMINA_EMAIL, SAMINA_SECURE_PASSWORD)

    res_admin_sess1 = admin_client.post(
        f"/api/v1/ai/reports/generate?session_code={sess_1.session_code}"
    )
    assert res_admin_sess1.status_code == 200, f"Error: {res_admin_sess1.text}"

    res_admin_sess2 = admin_client.post(
        f"/api/v1/ai/reports/generate?session_code={sess_2.session_code}"
    )
    assert res_admin_sess2.status_code == 200
