"""Admin Authentication and Audit Service.

Manages persistent admin authentication, Argon2id verification, account lockout policies,
anti-enumeration timing neutralization, and audit logging.
"""

from __future__ import annotations

import logging
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID, uuid4

from sqlalchemy import select

from neuroproctor.modules.demo_university.persistence import DatabaseManager
from neuroproctor.modules.identity.admin_models import (
    AdminAuditLogRow,
    AdminCredential,
    AdminCredentialRow,
    utcnow,
)
from neuroproctor.modules.identity.passwords import (
    dummy_verify_password,
    hash_password,
    validate_password_strength,
    verify_password,
)

logger = logging.getLogger("neuroproctor.admin_auth")

MAX_FAILED_ATTEMPTS = 5
LOCKOUT_MINUTES = 15


class AdminAuthService:
    """Service handling administrator credentials and access governance."""

    def __init__(self, db_manager: DatabaseManager | None = None) -> None:
        self.db = db_manager or DatabaseManager.get_instance()

    def get_admin_by_email(self, email: str) -> AdminCredential | None:
        norm_email = email.strip().lower()
        with self.db.session_scope() as session:
            row = session.scalar(
                select(AdminCredentialRow).where(AdminCredentialRow.email == norm_email)
            )
            return row.to_pydantic() if row else None

    def get_admin_by_id(self, admin_id: UUID) -> AdminCredential | None:
        with self.db.session_scope() as session:
            row = session.get(AdminCredentialRow, admin_id)
            return row.to_pydantic() if row else None

    def authenticate(
        self,
        email: str,
        password: str,
        client_ip: str | None = None,
    ) -> tuple[AdminCredential | None, str | None, dict[str, Any]]:
        """Authenticate administrator credentials securely.

        Returns:
            (admin_credential, error_code, details)
            If successful: (AdminCredential, None, {})
            If failed: (None, error_code, details_dict)
        """
        norm_email = (email or "").strip().lower()
        now = utcnow()

        with self.db.session_scope() as session:
            row = session.scalar(
                select(AdminCredentialRow).where(AdminCredentialRow.email == norm_email)
            )

            # 1. Anti-enumeration: if user doesn't exist, check invigilators or run dummy Argon2id derivation
            if row is None:
                from neuroproctor.modules.invigilators.models import InvigilatorCredentialRow
                from sqlalchemy import func

                invig_row = session.scalar(
                    select(InvigilatorCredentialRow).where(
                        func.lower(InvigilatorCredentialRow.email) == norm_email
                    )
                )
                if invig_row is not None:
                    # Account status check
                    if invig_row.status in ("DISABLED", "SUSPENDED"):
                        self._log_audit(
                            session=session,
                            action="auth.invigilator_login_failure",
                            status="DENIED",
                            institution_id=invig_row.institution_id,
                            actor_id=invig_row.id,
                            actor_email=norm_email,
                            client_ip=client_ip,
                            details={"reason": "account_disabled", "status": invig_row.status},
                        )
                        logger.warning(
                            "AUDIT ALERT [INVIGILATOR_LOGIN_DENIED]: Deactivated invigilator %s attempted login from IP %s",
                            norm_email,
                            client_ip,
                        )
                        return None, "ACCOUNT_DISABLED", {"message": "Invigilator access has been deactivated"}

                    if invig_row.status in ("INVITED", "PENDING_ACTIVATION") or not invig_row.password_hash:
                        self._log_audit(
                            session=session,
                            action="auth.invigilator_login_failure",
                            status="DENIED",
                            institution_id=invig_row.institution_id,
                            actor_id=invig_row.id,
                            actor_email=norm_email,
                            client_ip=client_ip,
                            details={"reason": "account_pending_activation", "status": invig_row.status},
                        )
                        return None, "ACCOUNT_PENDING_ACTIVATION", {
                            "message": "Account is pending activation. Please accept your invitation first."
                        }

                    # Check Lockout Status
                    if invig_row.locked_until is not None:
                        locked_until_utc = (
                            invig_row.locked_until.replace(tzinfo=UTC)
                            if invig_row.locked_until.tzinfo is None
                            else invig_row.locked_until
                        )
                        if locked_until_utc > now:
                            remaining_seconds = int((locked_until_utc - now).total_seconds())
                            self._log_audit(
                                session=session,
                                action="auth.invigilator_login_locked",
                                status="LOCKED",
                                institution_id=invig_row.institution_id,
                                actor_id=invig_row.id,
                                actor_email=norm_email,
                                client_ip=client_ip,
                                details={"remaining_seconds": remaining_seconds},
                            )
                            return (
                                None,
                                "ACCOUNT_LOCKED",
                                {
                                    "message": f"Account is temporarily locked. Try again in {max(1, remaining_seconds // 60)} minutes.",
                                    "remaining_seconds": remaining_seconds,
                                },
                            )
                        else:
                            invig_row.locked_until = None
                            invig_row.failed_attempts = 0

                    # Verify Argon2id Password Hash
                    valid = verify_password(password, invig_row.password_hash)
                    if not valid:
                        invig_row.failed_attempts += 1
                        attempts = invig_row.failed_attempts

                        if attempts >= MAX_FAILED_ATTEMPTS:
                            invig_row.locked_until = now + timedelta(minutes=LOCKOUT_MINUTES)
                            self._log_audit(
                                session=session,
                                action="auth.invigilator_account_locked",
                                status="LOCKED",
                                institution_id=invig_row.institution_id,
                                actor_id=invig_row.id,
                                actor_email=norm_email,
                                client_ip=client_ip,
                                details={"attempts": attempts, "locked_for_minutes": LOCKOUT_MINUTES},
                            )
                            return (
                                None,
                                "ACCOUNT_LOCKED",
                                {
                                    "message": f"Too many failed login attempts. Account locked for {LOCKOUT_MINUTES} minutes.",
                                    "remaining_seconds": LOCKOUT_MINUTES * 60,
                                },
                            )

                        self._log_audit(
                            session=session,
                            action="auth.invigilator_login_failure",
                            status="FAILURE",
                            institution_id=invig_row.institution_id,
                            actor_id=invig_row.id,
                            actor_email=norm_email,
                            client_ip=client_ip,
                            details={"attempts": attempts, "remaining_attempts": MAX_FAILED_ATTEMPTS - attempts},
                        )
                        return None, "INVALID_CREDENTIALS", {"message": "Invalid email or password"}

                    # Successful Invigilator Authentication
                    invig_row.failed_attempts = 0
                    invig_row.locked_until = None
                    invig_row.updated_at = now
                    invig_dto = AdminCredential(
                        id=invig_row.id,
                        institution_id=invig_row.institution_id,
                        email=invig_row.email,
                        full_name=invig_row.full_name,
                        staff_number=invig_row.staff_number,
                        role="invigilator",
                        status="active",
                        created_at=invig_row.created_at,
                        updated_at=invig_row.updated_at,
                    )
                    self._log_audit(
                        session=session,
                        action="auth.invigilator_login_success",
                        status="SUCCESS",
                        institution_id=invig_row.institution_id,
                        actor_id=invig_row.id,
                        actor_email=norm_email,
                        client_ip=client_ip,
                        details={"role": "invigilator"},
                    )
                    logger.info(
                        "AUDIT SUCCESS [INVIGILATOR_LOGIN_SUCCESS]: Invigilator %s logged in successfully from IP %s",
                        norm_email,
                        client_ip,
                    )
                    return invig_dto, None, {}

                # Neither Admin nor Invigilator found: anti-enumeration
                dummy_verify_password(password)
                self._log_audit(
                    session=session,
                    action="auth.admin_login_failure",
                    status="FAILURE",
                    actor_email=norm_email,
                    client_ip=client_ip,
                    details={"reason": "user_not_found"},
                )
                logger.warning(
                    "AUDIT ALERT [ADMIN_LOGIN_FAILED]: Authentication attempt for unknown email %s from IP %s",
                    norm_email,
                    client_ip,
                )
                return None, "INVALID_CREDENTIALS", {"message": "Invalid email or password"}

            # 2. Check Account Status (Disabled)
            if row.status != "active":
                self._log_audit(
                    session=session,
                    action="auth.admin_login_failure",
                    status="DENIED",
                    institution_id=row.institution_id,
                    actor_id=row.id,
                    actor_email=norm_email,
                    client_ip=client_ip,
                    details={"reason": "account_disabled", "status": row.status},
                )
                logger.warning(
                    "AUDIT ALERT [ADMIN_LOGIN_DENIED]: Deactivated account %s attempted login from IP %s",
                    norm_email,
                    client_ip,
                )
                return None, "ACCOUNT_DISABLED", {"message": "Account has been deactivated"}

            # 3. Check Lockout Status
            if row.locked_until is not None:
                locked_until_utc = (
                    row.locked_until.replace(tzinfo=UTC)
                    if row.locked_until.tzinfo is None
                    else row.locked_until
                )
                if locked_until_utc > now:
                    remaining_seconds = int((locked_until_utc - now).total_seconds())
                    self._log_audit(
                        session=session,
                        action="auth.admin_login_locked",
                        status="LOCKED",
                        institution_id=row.institution_id,
                        actor_id=row.id,
                        actor_email=norm_email,
                        client_ip=client_ip,
                        details={"remaining_seconds": remaining_seconds},
                    )
                    logger.warning(
                        "AUDIT ALERT [ADMIN_LOGIN_LOCKED]: Locked account %s attempted login from IP %s. Remaining: %ds",
                        norm_email,
                        client_ip,
                        remaining_seconds,
                    )
                    return (
                        None,
                        "ACCOUNT_LOCKED",
                        {
                            "message": f"Account is temporarily locked. Try again in {max(1, remaining_seconds // 60)} minutes.",
                            "remaining_seconds": remaining_seconds,
                        },
                    )
                else:
                    # Lock expired, reset failed counter
                    row.locked_until = None
                    row.failed_login_attempts = 0

            # 4. Verify Argon2id Password Hash
            valid = verify_password(password, row.password_hash)
            if not valid:
                row.failed_login_attempts += 1
                attempts = row.failed_login_attempts

                if attempts >= MAX_FAILED_ATTEMPTS:
                    row.locked_until = now + timedelta(minutes=LOCKOUT_MINUTES)
                    self._log_audit(
                        session=session,
                        action="auth.admin_account_locked",
                        status="LOCKED",
                        institution_id=row.institution_id,
                        actor_id=row.id,
                        actor_email=norm_email,
                        client_ip=client_ip,
                        details={"attempts": attempts, "locked_for_minutes": LOCKOUT_MINUTES},
                    )
                    logger.warning(
                        "AUDIT ALERT [ADMIN_ACCOUNT_LOCKED]: Account %s locked after %d failed attempts from IP %s",
                        norm_email,
                        attempts,
                        client_ip,
                    )
                    return (
                        None,
                        "ACCOUNT_LOCKED",
                        {
                            "message": f"Too many failed login attempts. Account locked for {LOCKOUT_MINUTES} minutes.",
                            "remaining_seconds": LOCKOUT_MINUTES * 60,
                        },
                    )

                self._log_audit(
                    session=session,
                    action="auth.admin_login_failure",
                    status="FAILURE",
                    institution_id=row.institution_id,
                    actor_id=row.id,
                    actor_email=norm_email,
                    client_ip=client_ip,
                    details={"attempts": attempts, "remaining_attempts": MAX_FAILED_ATTEMPTS - attempts},
                )
                logger.warning(
                    "AUDIT ALERT [ADMIN_LOGIN_FAILED]: Incorrect password for %s (attempt %d/%d) from IP %s",
                    norm_email,
                    attempts,
                    MAX_FAILED_ATTEMPTS,
                    client_ip,
                )
                return None, "INVALID_CREDENTIALS", {"message": "Invalid email or password"}

            # 5. Successful Authentication
            row.failed_login_attempts = 0
            row.locked_until = None
            row.last_login_at = now
            admin_dto = row.to_pydantic()

            self._log_audit(
                session=session,
                action="auth.admin_login_success",
                status="SUCCESS",
                institution_id=row.institution_id,
                actor_id=row.id,
                actor_email=norm_email,
                client_ip=client_ip,
                details={"role": row.role},
            )
            logger.info(
                "AUDIT SUCCESS [ADMIN_LOGIN_SUCCESS]: Administrator %s (%s) logged in successfully from IP %s",
                norm_email,
                row.role,
                client_ip,
            )
            return admin_dto, None, {}

    def create_admin(
        self,
        email: str,
        password: str,
        full_name: str,
        staff_number: str,
        institution_id: UUID,
        role: str = "university_admin",
        client_ip: str | None = None,
    ) -> AdminCredential:
        """Create a new administrator credential with password complexity validation."""
        norm_email = email.strip().lower()
        if not norm_email or "@" not in norm_email:
            raise ValueError("Valid email address is required")

        valid, error_msg = validate_password_strength(password)
        if not valid:
            raise ValueError(error_msg)

        now = utcnow()
        with self.db.session_scope() as session:
            existing = session.scalar(
                select(AdminCredentialRow).where(AdminCredentialRow.email == norm_email)
            )
            if existing is not None:
                raise ValueError(f"Administrator with email '{norm_email}' already exists")

            pw_hash = hash_password(password)
            row = AdminCredentialRow(
                id=uuid4(),
                institution_id=institution_id,
                email=norm_email,
                full_name=full_name.strip(),
                staff_number=staff_number.strip(),
                password_hash=pw_hash,
                role=role,
                status="active",
                failed_login_attempts=0,
                locked_until=None,
                last_login_at=None,
                created_at=now,
                updated_at=now,
            )
            session.add(row)
            session.flush()

            self._log_audit(
                session=session,
                action="auth.admin_bootstrapped",
                status="SUCCESS",
                institution_id=institution_id,
                actor_id=row.id,
                actor_email=norm_email,
                client_ip=client_ip,
                details={"role": role, "staff_number": staff_number},
            )
            logger.info(
                "AUDIT SUCCESS [ADMIN_BOOTSTRAPPED]: Administrator account %s created for institution %s",
                norm_email,
                institution_id,
            )
            return row.to_pydantic()

    def reset_admin_password(
        self,
        email: str,
        new_password: str,
        client_ip: str | None = None,
    ) -> AdminCredential:
        """Reset password and reactivate an existing administrator account securely."""
        norm_email = email.strip().lower()
        valid, error_msg = validate_password_strength(new_password)
        if not valid:
            raise ValueError(error_msg)

        now = utcnow()
        with self.db.session_scope() as session:
            row = session.scalar(
                select(AdminCredentialRow).where(AdminCredentialRow.email == norm_email)
            )
            if row is None:
                raise ValueError(f"Administrator with email '{norm_email}' does not exist")

            row.password_hash = hash_password(new_password)
            row.status = "active"
            row.failed_login_attempts = 0
            row.locked_until = None
            row.updated_at = now

            self._log_audit(
                session=session,
                action="auth.admin_password_reset",
                status="SUCCESS",
                institution_id=row.institution_id,
                actor_id=row.id,
                actor_email=norm_email,
                client_ip=client_ip,
                details={"action": "password_reset_and_reactivated"},
            )
            logger.info(
                "AUDIT SUCCESS [ADMIN_PASSWORD_RESET]: Password reset and account reactivated for %s",
                norm_email,
            )
            return row.to_pydantic()

    def reset_invigilator_password(
        self,
        email: str,
        new_password: str,
        actor_admin_id: UUID | None = None,
        actor_admin_email: str | None = None,
        client_ip: str | None = None,
    ) -> None:
        """Reset password and activate an existing invigilator account securely."""
        from sqlalchemy import func
        from neuroproctor.modules.invigilators.models import InvigilatorCredentialRow

        norm_email = email.strip().lower()
        valid, error_msg = validate_password_strength(new_password)
        if not valid:
            raise ValueError(error_msg)

        now = utcnow()
        with self.db.session_scope() as session:
            row = session.scalar(
                select(InvigilatorCredentialRow).where(
                    func.lower(InvigilatorCredentialRow.email) == norm_email
                )
            )
            if row is None:
                raise ValueError(f"Invigilator with email '{norm_email}' does not exist")

            row.password_hash = hash_password(new_password)
            row.status = "ACTIVE"
            row.failed_attempts = 0
            row.locked_until = None
            row.updated_at = now

            self._log_audit(
                session=session,
                action="auth.invigilator_password_reset",
                status="SUCCESS",
                institution_id=row.institution_id,
                actor_id=actor_admin_id,
                actor_email=actor_admin_email or "system_admin",
                client_ip=client_ip,
                details={
                    "action": "admin_reset_invigilator_password",
                    "target_invigilator_id": str(row.id),
                    "target_email": row.email,
                    "target_status": row.status,
                },
            )
            logger.info(
                "AUDIT SUCCESS [INVIGILATOR_PASSWORD_RESET]: Admin %s reset password for %s",
                actor_admin_email or "system_admin",
                norm_email,
            )

    def _log_audit(
        self,
        session: Any,
        action: str,
        status: str,
        institution_id: UUID | None = None,
        actor_id: UUID | None = None,
        actor_email: str | None = None,
        client_ip: str | None = None,
        details: dict[str, Any] | None = None,
    ) -> None:
        try:
            entry = AdminAuditLogRow(
                id=uuid4(),
                institution_id=institution_id,
                actor_id=actor_id,
                actor_email=actor_email,
                action=action,
                status=status,
                client_ip=client_ip,
                details=details,
                created_at=utcnow(),
            )
            session.add(entry)
        except Exception as exc:
            logger.error("Failed to persist audit log: %s", exc)
