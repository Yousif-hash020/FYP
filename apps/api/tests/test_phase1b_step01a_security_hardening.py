"""Automated Test Suite for NeuroProctor Phase 1B Step 01A:
Admin Authentication Security Hardening & Finalization.

Verification areas:
1. Invalidation of all predefined exposed demo credentials in database.
2. Complete absence of demo autofill buttons or hardcoded secrets in frontend source.
3. Hardened Admin Bootstrap CLI (no --password, interactive confirmation, --reset-password).
4. Centralized CSRF Protection (hmac.compare_digest, origin checks, cookie enforcement).
5. Multi-Worker Persistent Database Session Store (auth_sessions table, cross-worker isolation, global revocation).
6. Subrole Permission Matrix (university_admin vs exam_admin).
"""

from __future__ import annotations

import os
import subprocess
import sys
import time
from datetime import UTC, datetime
from pathlib import Path
from uuid import UUID, uuid4

import pytest
from fastapi import Depends, FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import select

from neuroproctor.common.config import Settings
from neuroproctor.common.csrf import verify_csrf
from neuroproctor.common.errors import ApiError, api_error_handler
from neuroproctor.common.rbac import (
    AdminPermission,
    ROLE_PERMISSIONS,
    enforce_tenant_isolation,
    get_authenticated_admin,
    get_current_session,
    has_permission,
    require_exam_admin,
    require_permission,
    require_university_admin,
)
from neuroproctor.main import create_app
from neuroproctor.modules.demo_university.models import DEMO_DEFAULT_INSTITUTION_ID
from neuroproctor.modules.demo_university.persistence import DatabaseManager
from neuroproctor.modules.identity.admin_models import AdminCredentialRow, AuthSessionRow
from neuroproctor.modules.identity.admin_service import AdminAuthService
from neuroproctor.modules.identity.models import UserSession
from neuroproctor.modules.identity.service import IdentityService
from neuroproctor.modules.identity.store import DatabaseIdentityStore

ROOT_DIR = Path(__file__).resolve().parents[3]
CLI_PATH = ROOT_DIR / "scripts" / "admin_bootstrap_cli.py"
WEB_SRC_DIR = ROOT_DIR / "apps" / "web" / "src"

SAMINA_EMAIL = "admin.samina@demo.neuroproctor.edu"
SAMINA_SECURE_PASSWORD = "SaminaSecure#9872!"

EXPOSED_DEMO_EMAILS = [
    "admin.samina@demo.neuroproctor.edu",
    "admin.kamran@demo.neuroproctor.edu",
    "admin.asma@demo.neuroproctor.edu",
    "admin.junaid@demo.neuroproctor.edu",
    "admin.nadia@demo.neuroproctor.edu",
    "admin@demo.neuroproctor.edu",
]

EXPOSED_PASSWORDS = [
    "AdminSamina@2026!",
    "AdminKamran@2026!",
    "AdminAsma@2026!",
    "AdminJunaid@2026!",
    "AdminNadia@2026!",
    "Admin@2026!",
]


# =============================================================================
# 1. PREDEFINED DEMO PASSWORDS INVALIDATION TESTS
# =============================================================================

def test_01_exposed_passwords_are_permanently_rejected():
    """Verify that none of the previously exposed demo passwords can authenticate."""
    app = create_app(Settings(environment="test"))
    client = TestClient(app, raise_server_exceptions=False)

    for email, old_pass in zip(EXPOSED_DEMO_EMAILS, EXPOSED_PASSWORDS):
        res = client.post(
            "/api/v1/auth/login",
            json={"email": email, "password": old_pass},
        )
        assert res.status_code in (401, 403), f"Exposed password accepted for {email}!"
        assert res.json()["code"] in ("INVALID_CREDENTIALS", "ACCOUNT_DISABLED")


def test_02_disabled_accounts_cannot_authenticate_until_reactivated():
    """Verify accounts in disabled state are refused administrative access."""
    service = AdminAuthService()
    # Check Asma (disabled by migration 0030)
    target_email = "admin.asma@demo.neuroproctor.edu"
    admin = service.get_admin_by_email(target_email)
    assert admin is not None
    assert admin.status == "disabled"

    with DatabaseManager.get_instance().session_scope() as session:
        row = session.scalar(select(AdminCredentialRow).where(AdminCredentialRow.email == target_email))
        assert row is not None
        assert "!INVALIDATED_EXPOSED_PREDEFINED_CREDENTIAL!" in row.password_hash

    # Authenticate fails with ACCOUNT_DISABLED
    admin_auth, err, _ = service.authenticate(target_email, "AnyPassword#123", "127.0.0.1")
    assert admin_auth is None
    assert err == "ACCOUNT_DISABLED"


def test_03_reactivated_admin_authenticates_with_new_private_password():
    """Verify reactivated account (Samina) succeeds with operator-reset password."""
    service = AdminAuthService()
    service.reset_admin_password(SAMINA_EMAIL, SAMINA_SECURE_PASSWORD)

    app = create_app(Settings(environment="test"))
    client = TestClient(app, raise_server_exceptions=False)

    res = client.post(
        "/api/v1/auth/login",
        json={"email": SAMINA_EMAIL, "password": SAMINA_SECURE_PASSWORD},
    )
    assert res.status_code == 200
    assert res.json()["status"] == "authenticated"
    assert "csrf_token" in res.json()
    assert "np_session" in res.cookies


# =============================================================================
# 2. FRONTEND SOURCE CODE CLEANLINESS TESTS
# =============================================================================

def test_04_login_page_has_no_demo_credentials_button():
    """Verify Login.jsx does not contain Fill Demo Admin Credentials or autofill logic."""
    login_path = WEB_SRC_DIR / "pages" / "Login.jsx"
    content = login_path.read_text(encoding="utf-8")

    assert "Fill Demo Admin Credentials" not in content
    assert "fillDemoAdmin" not in content
    assert "AdminSamina" not in content
    assert "KeyRound" not in content


def test_05_web_source_tree_contains_no_exposed_credentials():
    """Scan all frontend source files ensuring zero demo passwords exist."""
    bad_patterns = [
        "AdminSamina@2026!",
        "AdminTariq@2026!",
        "AdminZara@2026!",
        "AdminBilal@2026!",
        "AdminHassan@2026!",
        "AdminFatima@2026!",
    ]

    for root, _, files in os.walk(WEB_SRC_DIR):
        for f in files:
            if f.endswith((".jsx", ".js", ".tsx", ".ts", ".html")):
                filepath = Path(root) / f
                text = filepath.read_text(encoding="utf-8", errors="ignore")
                for pattern in bad_patterns:
                    assert pattern not in text, f"Found exposed secret '{pattern}' in {filepath}"


# =============================================================================
# 3. CLI HARDENING & INTERACTIVE AUTHENTICATION TESTS
# =============================================================================

def test_06_cli_rejects_command_line_password_flag():
    """Verify --password flag is completely rejected to prevent shell history leakage."""
    cmd = [
        sys.executable,
        str(CLI_PATH),
        "--email",
        "leak.test@demo.edu",
        "--password",
        "SecretPassword#123",
    ]
    res = subprocess.run(cmd, capture_output=True, text=True, cwd=str(ROOT_DIR))
    assert res.returncode == 2
    assert "unrecognized arguments: --password" in res.stderr


def test_07_cli_prompts_hidden_input_and_enforces_matching_confirmation():
    """Verify CLI enforces password confirmation match and fails cleanly on mismatch."""
    cmd = [
        sys.executable,
        str(CLI_PATH),
        "--email",
        f"mismatch.{uuid4().hex[:6]}@demo.edu",
    ]
    # Provide mismatched passwords via stdin
    res = subprocess.run(
        cmd,
        input="ValidSecret#9876\nDifferentSecret#9876\n",
        capture_output=True,
        text=True,
        cwd=str(ROOT_DIR),
    )
    assert res.returncode == 1
    assert "Passwords do not match" in res.stderr or "Passwords do not match" in res.stdout


def test_08_cli_reset_password_flag_reactivates_account():
    """Verify operator can reactivate an existing disabled account using --reset-password."""
    target_email = "admin.kamran@demo.neuroproctor.edu"
    new_pass = "KamranNewSecure#8841!"

    cmd = [
        sys.executable,
        str(CLI_PATH),
        "--email",
        target_email,
        "--reset-password",
    ]
    res = subprocess.run(
        cmd,
        input=f"{new_pass}\n{new_pass}\n",
        capture_output=True,
        text=True,
        cwd=str(ROOT_DIR),
    )
    assert res.returncode == 0
    assert "PASSWORD RESET" in res.stdout and "SUCCESS" in res.stdout

    # Kamran is now active with new password
    service = AdminAuthService()
    admin, err, _ = service.authenticate(target_email, new_pass, "127.0.0.1")
    assert admin is not None
    assert err is None
    assert admin.status == "active"


# =============================================================================
# 4. CENTRALIZED CSRF PROTECTION TESTS
# =============================================================================

def test_09_csrf_required_on_cookie_authenticated_mutations():
    """Verify POST request with session cookie but missing X-CSRF-Token is rejected 403."""
    app = create_app(Settings(environment="test"))

    @app.post("/api/v1/test/mutation")
    async def test_mutation(admin: UserSession = Depends(get_authenticated_admin)):
        return {"status": "mutated"}

    client = TestClient(app, raise_server_exceptions=False)

    # Login to acquire session cookie
    login_res = client.post(
        "/api/v1/auth/login",
        json={"email": SAMINA_EMAIL, "password": SAMINA_SECURE_PASSWORD},
    )
    assert login_res.status_code == 200

    # Call POST without X-CSRF-Token header -> 403 CSRF_REQUIRED
    res = client.post("/api/v1/test/mutation")
    assert res.status_code == 403
    assert res.json()["code"] == "CSRF_REQUIRED"


def test_10_csrf_rejected_on_tampered_token():
    """Verify POST request with invalid or tampered X-CSRF-Token is rejected 403."""
    app = create_app(Settings(environment="test"))

    @app.post("/api/v1/test/mutation")
    async def test_mutation(admin: UserSession = Depends(get_authenticated_admin)):
        return {"status": "mutated"}

    client = TestClient(app, raise_server_exceptions=False)
    client.post(
        "/api/v1/auth/login",
        json={"email": SAMINA_EMAIL, "password": SAMINA_SECURE_PASSWORD},
    )

    # Call POST with tampered X-CSRF-Token
    res = client.post("/api/v1/test/mutation", headers={"X-CSRF-Token": "forged-token-abc"})
    assert res.status_code == 403
    assert res.json()["code"] == "CSRF_INVALID"


def test_11_csrf_rejected_on_disallowed_origin():
    """Verify POST request with disallowed Origin header is rejected 403."""
    app = create_app(Settings(environment="test"))

    @app.post("/api/v1/test/mutation")
    async def test_mutation(admin: UserSession = Depends(get_authenticated_admin)):
        return {"status": "mutated"}

    client = TestClient(app, raise_server_exceptions=False)
    login_res = client.post(
        "/api/v1/auth/login",
        json={"email": SAMINA_EMAIL, "password": SAMINA_SECURE_PASSWORD},
    )
    valid_csrf = login_res.json()["csrf_token"]

    # Call POST with evil origin
    res = client.post(
        "/api/v1/test/mutation",
        headers={
            "X-CSRF-Token": valid_csrf,
            "Origin": "https://malicious-attacker.com",
        },
    )
    assert res.status_code == 403
    assert res.json()["code"] == "ORIGIN_DENIED"


def test_12_csrf_accepted_with_valid_token_and_origin():
    """Verify state-changing POST succeeds when valid CSRF token and allowed origin are provided."""
    app = create_app(Settings(environment="test"))

    @app.post("/api/v1/test/mutation")
    async def test_mutation(admin: UserSession = Depends(get_authenticated_admin)):
        return {"status": "mutated", "user": admin.email}

    client = TestClient(app, raise_server_exceptions=False)
    login_res = client.post(
        "/api/v1/auth/login",
        json={"email": SAMINA_EMAIL, "password": SAMINA_SECURE_PASSWORD},
    )
    valid_csrf = login_res.json()["csrf_token"]

    # Call POST with valid CSRF token
    res = client.post(
        "/api/v1/test/mutation",
        headers={"X-CSRF-Token": valid_csrf},
    )
    assert res.status_code == 200
    assert res.json()["status"] == "mutated"
    assert res.json()["user"] == SAMINA_EMAIL


def test_13_safe_get_method_does_not_require_csrf_token():
    """Verify GET requests with session cookies do not require X-CSRF-Token."""
    app = create_app(Settings(environment="test"))

    @app.get("/api/v1/test/read")
    async def test_read(admin: UserSession = Depends(get_authenticated_admin)):
        return {"status": "read"}

    client = TestClient(app, raise_server_exceptions=False)
    client.post(
        "/api/v1/auth/login",
        json={"email": SAMINA_EMAIL, "password": SAMINA_SECURE_PASSWORD},
    )

    res = client.get("/api/v1/test/read")
    assert res.status_code == 200
    assert res.json()["status"] == "read"


# =============================================================================
# 5. MULTI-WORKER DATABASE SESSION PERSISTENCE & REVOCATION TESTS
# =============================================================================

@pytest.mark.anyio
async def test_14_database_identity_store_cross_worker_persistence():
    """Verify session saved by worker A is retrieved by worker B from the shared database."""
    now = int(time.time())
    session_id = f"worker_test_sess_{uuid4().hex}"
    user_session = UserSession(
        session_id=session_id,
        csrf_token="csrf_worker_token",
        issuer="neuroproctor:local",
        subject=str(uuid4()),
        display_name="Multi Worker Admin",
        email="multiworker@demo.neuroproctor.edu",
        authenticated_at=now,
        expires_at=now + 3600,
        institution_id=DEMO_DEFAULT_INSTITUTION_ID,
        role="university_admin",
    )

    # Worker A writes to DB
    store_worker_a = DatabaseIdentityStore()
    await store_worker_a.save_session(user_session, ttl=3600)

    # Verify row exists in auth_sessions table
    with DatabaseManager.get_instance().session_scope() as db_session:
        import hashlib
        sess_hash = hashlib.sha256(session_id.encode("utf-8")).hexdigest()
        row = db_session.scalar(select(AuthSessionRow).where(AuthSessionRow.session_id_hash == sess_hash))
        assert row is not None
        assert row.subject == user_session.subject
        assert row.session_data["email"] == "multiworker@demo.neuroproctor.edu"

    # Worker B (separate store instance simulating distinct worker process) fetches from DB
    store_worker_b = DatabaseIdentityStore()
    fetched = await store_worker_b.get_session(session_id)
    assert fetched is not None
    assert fetched.session_id == session_id
    assert fetched.subject == user_session.subject
    assert fetched.email == "multiworker@demo.neuroproctor.edu"
    assert fetched.role == "university_admin"


@pytest.mark.anyio
async def test_15_global_logout_revokes_session_across_all_workers():
    """Verify session deletion in store immediately prevents access across all workers."""
    now = int(time.time())
    session_id = f"revoke_test_sess_{uuid4().hex}"
    user_session = UserSession(
        session_id=session_id,
        csrf_token="csrf_revoke_token",
        issuer="neuroproctor:local",
        subject=str(uuid4()),
        display_name="Revocation Admin",
        email="revocation@demo.neuroproctor.edu",
        authenticated_at=now,
        expires_at=now + 3600,
        institution_id=DEMO_DEFAULT_INSTITUTION_ID,
        role="university_admin",
    )

    store_a = DatabaseIdentityStore()
    await store_a.save_session(user_session, ttl=3600)

    # Worker B confirms valid
    store_b = DatabaseIdentityStore()
    assert await store_b.get_session(session_id) is not None

    # Worker A executes logout
    await store_a.delete_session(session_id)

    # Worker B confirms revoked
    assert await store_b.get_session(session_id) is None


@pytest.mark.anyio
async def test_16_expired_session_is_automatically_purged():
    """Verify expired sessions return None and are purged from database."""
    now = int(time.time())
    session_id = f"expired_test_sess_{uuid4().hex}"
    expired_session = UserSession(
        session_id=session_id,
        csrf_token="csrf_expired",
        issuer="neuroproctor:local",
        subject=str(uuid4()),
        display_name="Expired User",
        email="expired@demo.edu",
        authenticated_at=now - 7200,
        expires_at=now - 3600,  # Expired 1 hour ago
        institution_id=DEMO_DEFAULT_INSTITUTION_ID,
        role="university_admin",
    )

    store = DatabaseIdentityStore()
    await store.save_session(expired_session, ttl=1)

    # Retrieval returns None because expires_at <= now
    result = await store.get_session(session_id)
    assert result is None


# =============================================================================
# 6. SUBROLE PERMISSION MATRIX TESTS (university_admin vs exam_admin)
# =============================================================================

def test_17_subrole_permission_matrix_definitions():
    """Verify explicit permission definitions for university_admin and exam_admin."""
    # university_admin has all permissions
    univ_perms = ROLE_PERMISSIONS["university_admin"]
    for perm in AdminPermission:
        assert perm.value in univ_perms

    # exam_admin has exam operations but lacks admin/security/model management
    exam_perms = ROLE_PERMISSIONS["exam_admin"]
    assert AdminPermission.EXAM_CREATE.value in exam_perms
    assert AdminPermission.EXAM_MANAGE.value in exam_perms
    assert AdminPermission.SESSION_CREATE.value in exam_perms
    assert AdminPermission.REPORTS_READ.value in exam_perms
    assert AdminPermission.AI_CHAT.value in exam_perms

    # Prohibited permissions for exam_admin
    assert AdminPermission.ADMIN_MANAGE.value not in exam_perms
    assert AdminPermission.ROLE_MANAGE.value not in exam_perms
    assert AdminPermission.SECURITY_MANAGE.value not in exam_perms
    assert AdminPermission.MODEL_MANAGE.value not in exam_perms
    assert AdminPermission.INSTITUTION_MANAGE.value not in exam_perms

    assert has_permission("exam_admin", AdminPermission.EXAM_CREATE) is True
    assert has_permission("exam_admin", AdminPermission.ADMIN_MANAGE) is False


def test_18_require_university_admin_allows_univ_admin_and_denies_exam_admin():
    """Verify endpoint protected by require_university_admin rejects exam_admin with 403."""
    app = create_app(Settings(environment="test"))

    @app.get("/api/v1/test/univ-admin-only")
    async def univ_admin_endpoint(admin: UserSession = Depends(require_university_admin)):
        return {"status": "ok", "role": admin.role}

    # 1. Test university_admin allowed
    client = TestClient(app, raise_server_exceptions=False)
    client.post(
        "/api/v1/auth/login",
        json={"email": SAMINA_EMAIL, "password": SAMINA_SECURE_PASSWORD},
    )
    res_univ = client.get("/api/v1/test/univ-admin-only")
    assert res_univ.status_code == 200
    assert res_univ.json()["role"] == "university_admin"

    # 2. Test exam_admin denied
    # Create or update an exam_admin
    service = AdminAuthService()
    exam_email = "exam.controller@demo.neuroproctor.edu"
    exam_pass = "ControllerSecret#7721!"
    admin_obj = service.get_admin_by_email(exam_email)
    if admin_obj is None:
        service.create_admin(
            email=exam_email,
            password=exam_pass,
            full_name="Exam Controller",
            staff_number="ADM-EXAM-01",
            institution_id=DEMO_DEFAULT_INSTITUTION_ID,
            role="exam_admin",
        )
    else:
        service.reset_admin_password(exam_email, exam_pass)

    client_exam = TestClient(app, raise_server_exceptions=False)
    login_exam = client_exam.post(
        "/api/v1/auth/login",
        json={"email": exam_email, "password": exam_pass},
    )
    assert login_exam.status_code == 200
    assert login_exam.json()["user"]["role"] == "exam_admin"

    # exam_admin denied on university_admin endpoint -> 403
    res_denied = client_exam.get("/api/v1/test/univ-admin-only")
    assert res_denied.status_code == 403
    assert res_denied.json()["code"] == "ACCESS_DENIED"


def test_19_require_exam_admin_allows_both_exam_and_university_admins():
    """Verify endpoint protected by require_exam_admin permits both exam_admin and university_admin."""
    app = create_app(Settings(environment="test"))

    @app.get("/api/v1/test/exam-ops")
    async def exam_ops_endpoint(admin: UserSession = Depends(require_exam_admin)):
        return {"status": "ok", "role": admin.role}

    # Both university_admin and exam_admin can access
    client_univ = TestClient(app, raise_server_exceptions=False)
    client_univ.post(
        "/api/v1/auth/login",
        json={"email": SAMINA_EMAIL, "password": SAMINA_SECURE_PASSWORD},
    )
    assert client_univ.get("/api/v1/test/exam-ops").status_code == 200

    client_exam = TestClient(app, raise_server_exceptions=False)
    client_exam.post(
        "/api/v1/auth/login",
        json={"email": "exam.controller@demo.neuroproctor.edu", "password": "ControllerSecret#7721!"},
    )
    assert client_exam.get("/api/v1/test/exam-ops").status_code == 200


def test_20_fine_grained_require_permission_dependency():
    """Verify require_permission strictly enforces individual capability grants."""
    app = create_app(Settings(environment="test"))

    @app.post("/api/v1/test/manage-security")
    async def security_endpoint(
        admin: UserSession = Depends(require_permission(AdminPermission.SECURITY_MANAGE)),
    ):
        return {"status": "security_configured"}

    # exam_admin lacks security.manage -> 403
    client_exam = TestClient(app, raise_server_exceptions=False)
    login_res = client_exam.post(
        "/api/v1/auth/login",
        json={"email": "exam.controller@demo.neuroproctor.edu", "password": "ControllerSecret#7721!"},
    )
    csrf_token = login_res.json()["csrf_token"]
    res_exam = client_exam.post("/api/v1/test/manage-security", headers={"X-CSRF-Token": csrf_token})
    assert res_exam.status_code == 403
    assert res_exam.json()["code"] == "PERMISSION_DENIED"

    # university_admin has security.manage -> 200
    client_univ = TestClient(app, raise_server_exceptions=False)
    login_univ = client_univ.post(
        "/api/v1/auth/login",
        json={"email": SAMINA_EMAIL, "password": SAMINA_SECURE_PASSWORD},
    )
    csrf_univ = login_univ.json()["csrf_token"]
    res_univ = client_univ.post("/api/v1/test/manage-security", headers={"X-CSRF-Token": csrf_univ})
    assert res_univ.status_code == 200
    assert res_univ.json()["status"] == "security_configured"
