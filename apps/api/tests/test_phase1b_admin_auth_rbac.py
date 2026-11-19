"""Comprehensive automated test suite for NeuroProctor Phase 1B Step 01:
Secure Admin Authentication & RBAC Foundation.

Tests:
1. Argon2id password hashing, verification, timing neutralization, complexity validation.
2. Admin Bootstrap CLI: creation, validation, duplicate rejection, error codes.
3. Persistent Admin Login: authentication, session issuance, cookies, wrong password, anti-enumeration.
4. Brute-force protection: 5 failed attempts trigger account lockout.
5. User profile /me and session endpoints with verified institutional role.
6. Admin logout & token revocation.
7. Centralized RBAC dependency: admin allowed, unauthenticated rejected (401), non-admin rejected (403).
8. Strict cross-institution tenant isolation (403 CROSS_TENANT_DENIED).
9. Zero student login enforcement.
10. Database persistence across process restart cycles.
"""

from __future__ import annotations

import os
import subprocess
import sys
from datetime import UTC, datetime
from pathlib import Path
from uuid import UUID, uuid4

import pytest
from fastapi import Depends, FastAPI
from fastapi.testclient import TestClient

from neuroproctor.common.config import Settings
from neuroproctor.common.errors import ApiError, api_error_handler
from neuroproctor.common.rbac import (
    enforce_tenant_isolation,
    get_authenticated_admin,
    get_current_session,
    require_role,
)
from neuroproctor.main import create_app
from neuroproctor.modules.demo_university.models import DEMO_DEFAULT_INSTITUTION_ID
from neuroproctor.modules.demo_university.persistence import DatabaseManager
from neuroproctor.modules.identity.admin_models import AdminCredentialRow
from neuroproctor.modules.identity.admin_service import AdminAuthService
from neuroproctor.modules.identity.models import UserSession
from neuroproctor.modules.identity.passwords import (
    dummy_verify_password,
    hash_password,
    validate_password_strength,
    verify_password,
)
from neuroproctor.modules.identity.service import IdentityService
from neuroproctor.modules.identity.store import InMemoryIdentityStore, _key

ROOT_DIR = Path(__file__).resolve().parents[3]
CLI_PATH = ROOT_DIR / "scripts" / "admin_bootstrap_cli.py"

ADMIN_SAMINA_EMAIL = "admin.samina@demo.neuroproctor.edu"
ADMIN_SAMINA_PASSWORD = "SaminaSecure#9872!"


@pytest.fixture(autouse=True)
def ensure_samina_active():
    from sqlalchemy import select
    service = AdminAuthService()
    service.reset_admin_password(ADMIN_SAMINA_EMAIL, ADMIN_SAMINA_PASSWORD)
    with DatabaseManager.get_instance().session_scope() as session:
        row = session.scalar(select(AdminCredentialRow).where(AdminCredentialRow.email == ADMIN_SAMINA_EMAIL))
        if row:
            row.failed_attempts = 0
            row.locked_until = None
            row.status = "active"


# =============================================================================
# 1. ARGON2ID PASSWORD SECURITY & COMPLEXITY TESTS
# =============================================================================

def test_01_argon2id_hashing_and_verification():
    """Verify that hash_password produces valid OWASP-compliant Argon2id strings."""
    plain = "ValidSecret@2026!"
    encoded = hash_password(plain)

    # Standard format: $argon2id$v=19$m=65536,t=3,p=4$<salt>$<hash>
    assert encoded.startswith("$argon2id$v=19$m=65536,t=3,p=4$")
    assert verify_password(plain, encoded) is True
    assert verify_password("WrongSecret@2026!", encoded) is False
    assert verify_password("", encoded) is False
    assert verify_password(plain, "") is False


def test_02_argon2id_dummy_verification_timing():
    """Verify dummy verification runs without error for uniform response timing."""
    result = dummy_verify_password("AnyGivenAttempt@2026!")
    assert result is False


def test_03_password_complexity_policy():
    """Verify strict password complexity rules."""
    # Too short (<12)
    ok, msg = validate_password_strength("Short1@")
    assert not ok
    assert "at least 12 characters" in msg

    # Missing uppercase
    ok, msg = validate_password_strength("nouppercase1234@")
    assert not ok
    assert "uppercase" in msg

    # Missing lowercase
    ok, msg = validate_password_strength("NOLOWERCASE1234@")
    assert not ok
    assert "lowercase" in msg

    # Missing number
    ok, msg = validate_password_strength("NoNumericDigits!@")
    assert not ok
    assert "numeric digit" in msg

    # Missing special character
    ok, msg = validate_password_strength("NoSpecialChar1234")
    assert not ok
    assert "special character" in msg

    # Valid institutional password
    ok, msg = validate_password_strength("StrongPass@2026!")
    assert ok


# =============================================================================
# 2. RESTRICTED ADMIN BOOTSTRAP CLI TESTS
# =============================================================================

def test_04_admin_bootstrap_cli_creates_admin():
    """Verify bootstrap CLI creates a persistent admin record with Argon2id hash via hidden input."""
    test_email = f"dean.test.{uuid4().hex[:6]}@demo.neuroproctor.edu"
    test_pass = "DeanSecure@2026!"

    cmd = [
        sys.executable,
        str(CLI_PATH),
        "--email",
        test_email,
        "--full-name",
        "Dean Test User",
        "--staff-number",
        f"STAFF-{uuid4().hex[:4].upper()}",
    ]
    result = subprocess.run(
        cmd,
        input=f"{test_pass}\n{test_pass}\n",
        capture_output=True,
        text=True,
        cwd=str(ROOT_DIR),
    )
    assert result.returncode == 0, f"CLI stderr: {result.stderr}"
    assert "SUCCESS" in result.stdout
    assert test_email in result.stdout

    # Verify record in database
    service = AdminAuthService()
    admin = service.get_admin_by_email(test_email)
    assert admin is not None
    assert admin.email == test_email
    assert admin.role == "university_admin"
    assert admin.status == "active"
    assert admin.full_name == "Dean Test User"


def test_05_admin_bootstrap_cli_rejects_duplicate():
    """Verify bootstrap CLI rejects duplicate admin creation without overwriting."""
    test_email = ADMIN_SAMINA_EMAIL
    cmd = [
        sys.executable,
        str(CLI_PATH),
        "--email",
        test_email,
    ]
    result = subprocess.run(
        cmd,
        input="ValidNewPassword@2026!\nValidNewPassword@2026!\n",
        capture_output=True,
        text=True,
        cwd=str(ROOT_DIR),
    )
    assert result.returncode != 0
    assert "already exists" in result.stderr or "already exists" in result.stdout


def test_06_admin_bootstrap_cli_rejects_weak_password():
    """Verify bootstrap CLI rejects passwords violating complexity policy."""
    cmd = [
        sys.executable,
        str(CLI_PATH),
        "--email",
        f"weak.{uuid4().hex[:4]}@demo.edu",
    ]
    result = subprocess.run(
        cmd,
        input="weak\nweak\n",
        capture_output=True,
        text=True,
        cwd=str(ROOT_DIR),
    )
    assert result.returncode != 0
    assert "Password must be at least 12 characters" in result.stderr or "Password must be at least 12 characters" in result.stdout


# =============================================================================
# 3. ADMIN AUTHENTICATION ENDPOINT TESTS
# =============================================================================

def test_07_admin_login_success():
    """Verify POST /api/v1/auth/login succeeds with valid credentials and issues session cookie."""
    app = create_app(Settings(environment="test"))
    client = TestClient(app, raise_server_exceptions=False)

    payload = {
        "email": ADMIN_SAMINA_EMAIL,
        "password": ADMIN_SAMINA_PASSWORD,
    }
    res = client.post("/api/v1/auth/login", json=payload)
    assert res.status_code == 200, res.text
    data = res.json()

    assert data["status"] == "authenticated"
    assert data["user"]["email"] == "admin.samina@demo.neuroproctor.edu"
    assert data["user"]["role"] == "university_admin"
    assert data["user"]["display_name"] == "Samina Sheikh"
    assert data["user"]["institution_id"] == str(DEMO_DEFAULT_INSTITUTION_ID)
    assert "csrf_token" in data
    assert "np_session" in res.cookies


def test_08_admin_login_wrong_password_generic_error():
    """Verify wrong password returns 401 with a generic error message (no information leakage)."""
    app = create_app(Settings(environment="test"))
    client = TestClient(app, raise_server_exceptions=False)

    payload = {
        "email": "admin.samina@demo.neuroproctor.edu",
        "password": "WrongPassword@2026!",
    }
    res = client.post("/api/v1/auth/login", json=payload)
    assert res.status_code == 401
    assert res.json()["code"] == "INVALID_CREDENTIALS"
    assert res.json()["message"] == "Invalid email or password"


def test_09_admin_login_unknown_email_anti_enumeration():
    """Verify non-existent email returns identical 401 generic error message."""
    app = create_app(Settings(environment="test"))
    client = TestClient(app, raise_server_exceptions=False)

    payload = {
        "email": f"nonexistent_{uuid4().hex[:6]}@demo.edu",
        "password": "SomeRandomPassword@2026!",
    }
    res = client.post("/api/v1/auth/login", json=payload)
    assert res.status_code == 401
    assert res.json()["code"] == "INVALID_CREDENTIALS"
    assert res.json()["message"] == "Invalid email or password"


def test_10_admin_account_lockout_after_five_failed_attempts():
    """Verify account is temporarily locked after 5 consecutive failed login attempts."""
    service = AdminAuthService()
    test_email = f"lockout.test.{uuid4().hex[:6]}@demo.edu"
    test_pass = "LockoutTarget@2026!"

    service.create_admin(
        email=test_email,
        password=test_pass,
        full_name="Lockout Target",
        staff_number="ADM-LOCK",
        institution_id=DEMO_DEFAULT_INSTITUTION_ID,
    )

    app = create_app(Settings(environment="test"))
    client = TestClient(app, raise_server_exceptions=False)

    # 4 failed attempts -> 401 INVALID_CREDENTIALS
    for _ in range(4):
        res = client.post(
            "/api/v1/auth/login",
            json={"email": test_email, "password": "WrongPassword@123!"},
        )
        assert res.status_code == 401
        assert res.json()["code"] == "INVALID_CREDENTIALS"

    # 5th failed attempt -> 423 ACCOUNT_LOCKED
    res5 = client.post(
        "/api/v1/auth/login",
        json={"email": test_email, "password": "WrongPassword@123!"},
    )
    assert res5.status_code == 423
    assert res5.json()["code"] == "ACCOUNT_LOCKED"
    assert "locked" in res5.json()["message"].lower()

    # Even with correct password, login is blocked while locked
    res_correct = client.post(
        "/api/v1/auth/login",
        json={"email": test_email, "password": test_pass},
    )
    assert res_correct.status_code == 423
    assert res_correct.json()["code"] == "ACCOUNT_LOCKED"


def test_11_admin_session_and_me_profile_endpoints():
    """Verify /api/v1/auth/session and /api/v1/auth/me return authenticated user profile."""
    app = create_app(Settings(environment="test"))
    client = TestClient(app, raise_server_exceptions=False)

    login_res = client.post(
        "/api/v1/auth/login",
        json={"email": ADMIN_SAMINA_EMAIL, "password": ADMIN_SAMINA_PASSWORD},
    )
    assert login_res.status_code == 200

    # /auth/session
    s_res = client.get("/api/v1/auth/session")
    assert s_res.status_code == 200
    s_data = s_res.json()
    assert s_data["user"]["email"] == ADMIN_SAMINA_EMAIL
    assert s_data["user"]["role"] == "university_admin"
    assert s_data["user"]["institution_id"] == str(DEMO_DEFAULT_INSTITUTION_ID)

    # /auth/me
    me_res = client.get("/api/v1/auth/me")
    assert me_res.status_code == 200
    me_data = me_res.json()
    assert me_data["email"] == ADMIN_SAMINA_EMAIL
    assert me_data["role"] == "university_admin"
    assert me_data["institution_id"] == str(DEMO_DEFAULT_INSTITUTION_ID)
    assert me_data["display_name"] == "Samina Sheikh"


def test_12_admin_logout_revokes_session():
    """Verify POST /api/v1/auth/logout revokes session and subsequent session checks return 401."""
    app = create_app(Settings(environment="test"))
    client = TestClient(app, raise_server_exceptions=False)

    # Login
    login_res = client.post(
        "/api/v1/auth/login",
        json={"email": ADMIN_SAMINA_EMAIL, "password": ADMIN_SAMINA_PASSWORD},
    )
    assert login_res.status_code == 200
    assert client.get("/api/v1/auth/session").status_code == 200
    csrf_token = login_res.json()["csrf_token"]

    # Logout with CSRF token
    logout_res = client.post("/api/v1/auth/logout", headers={"X-CSRF-Token": csrf_token})
    assert logout_res.status_code == 204

    # Subsequent check -> 401
    assert client.get("/api/v1/auth/session").status_code == 401


# =============================================================================
# 4. REUSABLE RBAC & TENANT ISOLATION TESTS
# =============================================================================

def test_13_rbac_unauthenticated_request_rejected_401():
    """Verify endpoints protected with get_authenticated_admin reject unauthenticated requests."""
    app = create_app(Settings(environment="test"))

    @app.get("/api/v1/test/admin-only")
    async def admin_only_endpoint(admin: UserSession = Depends(get_authenticated_admin)):
        return {"status": "ok", "user": admin.email}

    client = TestClient(app, raise_server_exceptions=False)
    res = client.get("/api/v1/test/admin-only")
    assert res.status_code == 401
    assert res.json()["code"] == "AUTHENTICATION_REQUIRED"


def test_14_rbac_admin_authorized_200():
    """Verify authenticated administrator is authorized for admin-protected endpoint."""
    app = create_app(Settings(environment="test"))

    @app.get("/api/v1/test/admin-only")
    async def admin_only_endpoint(admin: UserSession = Depends(get_authenticated_admin)):
        return {"status": "ok", "role": admin.role}

    client = TestClient(app, raise_server_exceptions=False)
    login_res = client.post(
        "/api/v1/auth/login",
        json={"email": ADMIN_SAMINA_EMAIL, "password": ADMIN_SAMINA_PASSWORD},
    )
    assert login_res.status_code == 200

    res = client.get("/api/v1/test/admin-only")
    assert res.status_code == 200
    assert res.json()["status"] == "ok"
    assert res.json()["role"] == "university_admin"


def test_15_rbac_non_admin_rejected_403_access_denied():
    """Verify non-admin roles (e.g. invigilator or student) are rejected with 403 ACCESS_DENIED."""
    app = create_app(Settings(environment="test"))

    @app.get("/api/v1/test/admin-only")
    async def admin_only_endpoint(admin: UserSession = Depends(get_authenticated_admin)):
        return {"status": "ok"}

    # Inject an active invigilator session
    store = InMemoryIdentityStore()
    now = int(datetime.now(UTC).timestamp())
    invig_session = UserSession(
        session_id="token_invig_session_12345",
        csrf_token="csrf_safe",
        issuer="https://idp.univ.edu",
        subject="invigilator-001",
        display_name="Demo Invigilator",
        email="invig.tariq@univ.edu",
        authenticated_at=now,
        expires_at=now + 3600,
        institution_id=DEMO_DEFAULT_INSTITUTION_ID,
        role="invigilator",
    )
    store._sessions[_key("session", invig_session.session_id)] = invig_session
    from unittest.mock import MagicMock
    app.state.identity_service = IdentityService(store, MagicMock(), transaction_ttl=300, session_ttl=3600)

    client = TestClient(app, raise_server_exceptions=False)
    res = client.get(
        "/api/v1/test/admin-only",
        headers={"Authorization": f"Bearer {invig_session.session_id}"},
    )
    assert res.status_code == 403
    assert res.json()["code"] == "ACCESS_DENIED"


def test_16_rbac_cross_institution_isolation_enforced():
    """Verify cross-institution operations are rejected with 403 CROSS_TENANT_DENIED."""
    app = create_app(Settings(environment="test"))

    @app.get("/api/v1/test/institution-data")
    async def institution_data(
        target_institution_id: UUID,
        admin: UserSession = Depends(get_authenticated_admin),
    ):
        enforce_tenant_isolation(admin, target_institution_id)
        return {"status": "authorized", "institution_id": str(target_institution_id)}

    client = TestClient(app, raise_server_exceptions=False)
    client.post(
        "/api/v1/auth/login",
        json={"email": ADMIN_SAMINA_EMAIL, "password": ADMIN_SAMINA_PASSWORD},
    )

    # Same institution -> 200
    res_same = client.get(
        f"/api/v1/test/institution-data?target_institution_id={DEMO_DEFAULT_INSTITUTION_ID}"
    )
    assert res_same.status_code == 200

    # Foreign institution -> 403 CROSS_TENANT_DENIED
    foreign_institution = uuid4()
    res_foreign = client.get(
        f"/api/v1/test/institution-data?target_institution_id={foreign_institution}"
    )
    assert res_foreign.status_code == 403
    assert res_foreign.json()["code"] == "CROSS_TENANT_DENIED"


def test_17_student_login_strictly_prohibited():
    """Verify that student login through admin auth endpoint is strictly rejected."""
    app = create_app(Settings(environment="test"))
    client = TestClient(app, raise_server_exceptions=False)

    # Student from demo_students: e.g. student.alina@demo.neuroproctor.edu
    res = client.post(
        "/api/v1/auth/login",
        json={"email": "student.alina@demo.neuroproctor.edu", "password": "StudentPassword123!"},
    )
    assert res.status_code == 401
    assert res.json()["code"] == "INVALID_CREDENTIALS"


# =============================================================================
# 5. PERSISTENCE ACROSS RESTART TESTS
# =============================================================================

def test_18_admin_credentials_persist_across_restarts():
    """Verify admin credentials and password hash survive engine reset and reload."""
    test_email = f"survive.test.{uuid4().hex[:6]}@demo.neuroproctor.edu"
    test_pass = "SurviveSecret@2026!"

    service1 = AdminAuthService()
    admin = service1.create_admin(
        email=test_email,
        password=test_pass,
        full_name="Survival Admin",
        staff_number="ADM-SURVIVE",
        institution_id=DEMO_DEFAULT_INSTITUTION_ID,
    )
    assert admin is not None

    # Reset DatabaseManager instance completely (simulate process restart)
    DatabaseManager.reset_instance()

    service2 = AdminAuthService()
    reloaded_admin, err, _ = service2.authenticate(test_email, test_pass, "127.0.0.1")
    assert reloaded_admin is not None
    assert err is None
    assert reloaded_admin.email == test_email
    assert reloaded_admin.full_name == "Survival Admin"
    assert reloaded_admin.role == "university_admin"
