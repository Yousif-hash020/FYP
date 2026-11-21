"""Tests for Invigilator Password Reset Authorization and Audit Principal Decoupling.

Validates:
1. Only authorized University Admin can invoke admin password reset for an invigilator.
2. Invigilator caller is rejected with HTTP 403 Forbidden.
3. Unauthenticated request is rejected with HTTP 401/403.
4. Audit log strictly records verified admin session principal as actor (actor_id, actor_email),
   while recording target invigilator in details (target_invigilator_id, target_email).
5. Self-service password changes remain on separate authorized endpoint (/change-password)
   and require current password verification.
"""

from __future__ import annotations

from uuid import UUID, uuid4
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from neuroproctor.common.config import Settings
from neuroproctor.main import create_app
from neuroproctor.modules.demo_university.models import DEMO_DEFAULT_INSTITUTION_ID
from neuroproctor.modules.demo_university.persistence import DatabaseManager
from neuroproctor.modules.identity.admin_models import AdminAuditLogRow, AdminCredentialRow
from neuroproctor.modules.identity.admin_service import AdminAuthService
from neuroproctor.modules.identity.passwords import hash_password
from neuroproctor.modules.invigilators.models import InvigilatorCredentialRow

ADMIN_EMAIL = "admin.samina@demo.neuroproctor.edu"
ADMIN_PASSWORD = "SaminaSecure#9872!"

TEST_INVIGILATOR_EMAIL = "auth.test.invigilator@demo.neuroproctor.edu"
INITIAL_INVIG_PASSWORD = "InitialPass#1234!A"
RESET_INVIG_PASSWORD = "AdminReset#9876!XYZ"
SELF_SERVICE_NEW_PASS = "SelfService#5432!ABC"


@pytest.fixture(scope="module")
def app_client():
    settings = Settings(environment="test")
    app = create_app(settings)
    client = TestClient(app, raise_server_exceptions=False)

    db = DatabaseManager.get_instance()
    with db.session_scope() as session:
        # Ensure Admin Samina exists
        samina = session.scalar(
            select(AdminCredentialRow).where(AdminCredentialRow.email == ADMIN_EMAIL)
        )
        if not samina:
            admin_svc = AdminAuthService(db)
            admin_svc.create_admin(
                email=ADMIN_EMAIL,
                password=ADMIN_PASSWORD,
                full_name="Dr. Samina Khan",
                staff_number="ADM-001",
                institution_id=DEMO_DEFAULT_INSTITUTION_ID,
                role="university_admin",
            )

        # Create or reset a dedicated test invigilator
        test_invig = session.scalar(
            select(InvigilatorCredentialRow).where(
                InvigilatorCredentialRow.email == TEST_INVIGILATOR_EMAIL
            )
        )
        if not test_invig:
            from datetime import UTC, datetime
            now = datetime.now(UTC)
            test_invig = InvigilatorCredentialRow(
                id=uuid4(),
                institution_id=DEMO_DEFAULT_INSTITUTION_ID,
                staff_number="INV-AUTH-TEST",
                email=TEST_INVIGILATOR_EMAIL,
                password_hash=hash_password(INITIAL_INVIG_PASSWORD),
                full_name="Auth Test Invigilator",
                department="Computer Science",
                role="invigilator",
                status="ACTIVE",
                failed_attempts=0,
                created_at=now,
                updated_at=now,
            )
            session.add(test_invig)
        else:
            test_invig.password_hash = hash_password(INITIAL_INVIG_PASSWORD)
            test_invig.status = "ACTIVE"
            test_invig.failed_attempts = 0

    return client


def _login(client: TestClient, email: str, password: str) -> dict:
    res = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert res.status_code == 200, f"Login failed for {email}: {res.text}"
    return res.json()


def test_invigilator_cannot_invoke_admin_password_reset(app_client):
    """An invigilator caller MUST be rejected with HTTP 403 Forbidden."""
    db = DatabaseManager.get_instance()
    with db.session_scope() as session:
        invig = session.scalar(
            select(InvigilatorCredentialRow).where(
                InvigilatorCredentialRow.email == TEST_INVIGILATOR_EMAIL
            )
        )
        assert invig is not None
        invig_id = invig.id

    # 1. Login as invigilator
    client = TestClient(app_client.app, raise_server_exceptions=False)
    login_data = _login(client, TEST_INVIGILATOR_EMAIL, INITIAL_INVIG_PASSWORD)
    csrf_token = login_data["csrf_token"]

    # 2. Attempt admin password reset
    res = client.post(
        f"/api/v1/invigilators/{invig_id}/reset-password",
        json={"new_password": "HackerAttempt#9999!"},
        headers={"X-CSRF-Token": csrf_token},
    )
    assert res.status_code == 403, f"Expected 403 Forbidden, got {res.status_code}: {res.text}"


def test_unauthenticated_admin_password_reset_rejected(app_client):
    """Unauthenticated request to reset password must fail with 401."""
    client = TestClient(app_client.app, raise_server_exceptions=False)
    dummy_id = uuid4()
    res = client.post(
        f"/api/v1/invigilators/{dummy_id}/reset-password",
        json={"new_password": "Unauthenticated#9999!"},
    )
    assert res.status_code in (401, 403)


def test_admin_can_reset_invigilator_password_with_proper_audit(app_client):
    """Admin resets invigilator password: audit actor is admin, target is invigilator."""
    db = DatabaseManager.get_instance()
    with db.session_scope() as session:
        invig = session.scalar(
            select(InvigilatorCredentialRow).where(
                InvigilatorCredentialRow.email == TEST_INVIGILATOR_EMAIL
            )
        )
        admin = session.scalar(
            select(AdminCredentialRow).where(AdminCredentialRow.email == ADMIN_EMAIL)
        )
        assert invig is not None
        assert admin is not None
        invig_id = invig.id
        admin_id = admin.id

    client = TestClient(app_client.app, raise_server_exceptions=False)
    admin_login = _login(client, ADMIN_EMAIL, ADMIN_PASSWORD)
    csrf_token = admin_login["csrf_token"]

    res = client.post(
        f"/api/v1/invigilators/{invig_id}/reset-password",
        json={"new_password": RESET_INVIG_PASSWORD},
        headers={"X-CSRF-Token": csrf_token},
    )
    assert res.status_code == 200, f"Password reset failed: {res.text}"
    data = res.json()
    assert data["id"] == str(invig_id)
    assert data["status"] == "ACTIVE"

    # Verify audit log in database
    with db.session_scope() as session:
        audit = session.scalar(
            select(AdminAuditLogRow)
            .where(AdminAuditLogRow.action == "auth.invigilator_password_reset")
            .order_by(AdminAuditLogRow.created_at.desc())
        )
        assert audit is not None
        assert audit.actor_id == admin_id, f"Expected actor_id={admin_id}, got {audit.actor_id}"
        assert audit.actor_email == ADMIN_EMAIL, f"Expected actor_email={ADMIN_EMAIL}, got {audit.actor_email}"
        assert audit.details is not None
        assert audit.details["target_invigilator_id"] == str(invig_id)
        assert audit.details["target_email"] == TEST_INVIGILATOR_EMAIL

    # Verify invigilator can log in with new password
    invig_client = TestClient(app_client.app, raise_server_exceptions=False)
    invig_login = _login(invig_client, TEST_INVIGILATOR_EMAIL, RESET_INVIG_PASSWORD)
    assert invig_login["user"]["role"] == "invigilator"


def test_invigilator_self_service_change_password(app_client):
    """Invigilator self-service password change requires current password and logs self-action."""
    invig_client = TestClient(app_client.app, raise_server_exceptions=False)
    invig_login = _login(invig_client, TEST_INVIGILATOR_EMAIL, RESET_INVIG_PASSWORD)
    csrf = invig_login["csrf_token"]

    # Wrong current password fails with 401
    bad_res = invig_client.post(
        "/api/v1/invigilators/change-password",
        json={"current_password": "WrongPassword#123", "new_password": SELF_SERVICE_NEW_PASS},
        headers={"X-CSRF-Token": csrf},
    )
    assert bad_res.status_code == 401

    # Correct current password succeeds
    ok_res = invig_client.post(
        "/api/v1/invigilators/change-password",
        json={"current_password": RESET_INVIG_PASSWORD, "new_password": SELF_SERVICE_NEW_PASS},
        headers={"X-CSRF-Token": csrf},
    )
    assert ok_res.status_code == 200
    assert ok_res.json()["status"] == "success"
