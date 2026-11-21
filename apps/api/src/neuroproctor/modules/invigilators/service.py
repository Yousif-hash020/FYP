"""Service layer for Invigilator Account Management, Secure Invitations, and Role Governance."""

from __future__ import annotations

import hashlib
import logging
import secrets
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID, uuid4

from sqlalchemy import delete, func, or_, select, update

from neuroproctor.common.email_service import EmailService
from neuroproctor.common.errors import ApiError
from neuroproctor.modules.demo_university.models import (
    DEMO_DEFAULT_INSTITUTION_ID,
    DemoGroupSessionRow,
    DemoInvigilatorRow,
    DemoSessionRow,
)
from neuroproctor.modules.demo_university.persistence import DatabaseManager
from neuroproctor.modules.identity.admin_models import AdminAuditLogRow
from neuroproctor.modules.identity.passwords import hash_password, validate_password_strength, verify_password
from neuroproctor.modules.invigilators.models import (
    CreateInvigilatorRequest,
    InvitationDetailsResponse,
    InvigilatorCredentialRow,
    InvigilatorInvitationRow,
    InvigilatorProfile,
    UpdateInvigilatorRequest,
)

logger = logging.getLogger("neuroproctor.invigilators")


class InvigilatorService:
    """Business logic for invigilator lifecycle and assignment management."""

    def __init__(self, db_manager: DatabaseManager | None = None) -> None:
        self._db = db_manager or DatabaseManager.get_instance()
        self._email_service = EmailService.get_instance()

    # -------------------------------------------------------------------------
    # Directory & Profile Queries
    # -------------------------------------------------------------------------

    def list_invigilators(
        self,
        institution_id: UUID,
        offset: int = 0,
        limit: int = 50,
        search: str | None = None,
    ) -> tuple[list[InvigilatorProfile], int]:
        """Query paginated list of invigilator accounts within the institution."""
        with self._db.session_scope() as session:
            stmt = select(InvigilatorCredentialRow).where(
                InvigilatorCredentialRow.institution_id == institution_id
            )
            if search and search.strip():
                term = f"%{search.strip()}%"
                stmt = stmt.where(
                    or_(
                        InvigilatorCredentialRow.full_name.ilike(term),
                        InvigilatorCredentialRow.email.ilike(term),
                        InvigilatorCredentialRow.staff_number.ilike(term),
                        InvigilatorCredentialRow.department.ilike(term),
                    )
                )

            total = session.scalar(select(func.count()).select_from(stmt.subquery())) or 0
            rows = session.scalars(stmt.offset(offset).limit(limit).order_by(InvigilatorCredentialRow.created_at.desc())).all()

            profiles = []
            for r in rows:
                assigned_count = self._count_assigned_sessions(session, r.id, r.invigilator_id)
                profiles.append(r.to_pydantic(assigned_sessions_count=assigned_count))

            return profiles, total

    def get_invigilator(self, institution_id: UUID, invigilator_id: UUID) -> InvigilatorProfile | None:
        """Fetch individual invigilator profile by ID."""
        with self._db.session_scope() as session:
            row = session.scalar(
                select(InvigilatorCredentialRow).where(
                    InvigilatorCredentialRow.id == invigilator_id,
                    InvigilatorCredentialRow.institution_id == institution_id,
                )
            )
            if not row:
                return None
            assigned_count = self._count_assigned_sessions(session, row.id, row.invigilator_id)
            return row.to_pydantic(assigned_sessions_count=assigned_count)

    def get_invigilator_by_email(self, email: str) -> InvigilatorCredentialRow | None:
        """Fetch internal credential row by email address."""
        with self._db.session_scope() as session:
            return session.scalar(
                select(InvigilatorCredentialRow).where(
                    func.lower(InvigilatorCredentialRow.email) == email.lower().strip()
                )
            )

    def _count_assigned_sessions(
        self, session: Any, credential_id: UUID, demo_invigilator_id: UUID | None
    ) -> int:
        """Count assigned examination sessions across demo_sessions and group_sessions."""
        target_ids = [credential_id]
        if demo_invigilator_id:
            target_ids.append(demo_invigilator_id)

        # Count from group_sessions
        group_count = session.scalar(
            select(func.count(DemoGroupSessionRow.id)).where(
                DemoGroupSessionRow.primary_invigilator_id.in_(target_ids)
            )
        ) or 0

        # Count from demo_sessions
        demo_count = session.scalar(
            select(func.count(DemoSessionRow.id)).where(
                DemoSessionRow.invigilator_id.in_(target_ids)
            )
        ) or 0

        return group_count + demo_count

    # -------------------------------------------------------------------------
    # Account Lifecycle Operations (University Admin only)
    # -------------------------------------------------------------------------

    async def create_invigilator(
        self,
        institution_id: UUID,
        data: CreateInvigilatorRequest,
        created_by_admin_id: UUID,
        base_url: str = "http://localhost:5173",
    ) -> tuple[InvigilatorProfile, str]:
        """Create a new invigilator account, generate invitation token, and send invitation."""
        email_clean = data.email.lower().strip()
        staff_num_clean = data.staff_number.strip()

        with self._db.session_scope() as session:
            # Check duplicate email in institution
            existing_email = session.scalar(
                select(InvigilatorCredentialRow).where(
                    InvigilatorCredentialRow.institution_id == institution_id,
                    func.lower(InvigilatorCredentialRow.email) == email_clean,
                )
            )
            if existing_email:
                raise ApiError(
                    "DUPLICATE_INVIGILATOR_EMAIL",
                    f"An invigilator with email '{email_clean}' already exists in this institution.",
                    409,
                )

            # Check duplicate staff number in institution
            existing_staff = session.scalar(
                select(InvigilatorCredentialRow).where(
                    InvigilatorCredentialRow.institution_id == institution_id,
                    InvigilatorCredentialRow.staff_number == staff_num_clean,
                )
            )
            if existing_staff:
                raise ApiError(
                    "DUPLICATE_STAFF_NUMBER",
                    f"Staff number '{staff_num_clean}' is already assigned to another invigilator.",
                    409,
                )

            # Check or create corresponding DemoInvigilatorRow for referential integrity
            demo_invig = session.scalar(
                select(DemoInvigilatorRow).where(
                    DemoInvigilatorRow.institution_id == institution_id,
                    func.lower(DemoInvigilatorRow.email) == email_clean,
                )
            )
            if not demo_invig:
                demo_invig = DemoInvigilatorRow(
                    id=uuid4(),
                    institution_id=institution_id,
                    staff_number=staff_num_clean,
                    full_name=data.full_name.strip(),
                    email=email_clean,
                    department=data.department.strip() if data.department else "General Examination",
                    assigned_exams_count=0,
                    is_demo=False,
                )
                session.add(demo_invig)
                session.flush()

            now = datetime.now(UTC)
            cred_row = InvigilatorCredentialRow(
                id=uuid4(),
                invigilator_id=demo_invig.id,
                institution_id=institution_id,
                staff_number=staff_num_clean,
                email=email_clean,
                password_hash=None,
                full_name=data.full_name.strip(),
                department=data.department.strip() if data.department else "General Examination",
                role="invigilator",
                status="INVITED",
                failed_attempts=0,
                created_at=now,
                updated_at=now,
            )
            session.add(cred_row)
            session.flush()

            # Generate cryptographically secure invitation token
            raw_token = secrets.token_urlsafe(32)
            token_hash = hashlib.sha256(raw_token.encode("utf-8")).hexdigest()
            expires_at = now + timedelta(hours=24)

            invite_row = InvigilatorInvitationRow(
                id=uuid4(),
                invigilator_credential_id=cred_row.id,
                institution_id=institution_id,
                email=email_clean,
                token_hash=token_hash,
                expires_at=expires_at,
                status="PENDING",
                created_by=created_by_admin_id,
                created_at=now,
            )
            session.add(invite_row)

            # Audit record
            audit = AdminAuditLogRow(
                id=uuid4(),
                actor_id=created_by_admin_id,
                actor_email=None,
                action="invigilator.created",
                status="SUCCESS",
                institution_id=institution_id,
                details={
                    "staff_number": staff_num_clean,
                    "full_name": cred_row.full_name,
                    "target_email": email_clean,
                    "invitation_expires_at": expires_at.isoformat(),
                },
                created_at=now,
            )
            session.add(audit)
            session.flush()

            profile = cred_row.to_pydantic(assigned_sessions_count=0)

        # Dispatch invitation email
        activation_url = f"{base_url}/accept-invitation?token={raw_token}"
        await self._email_service.send_invigilator_invitation(
            to_email=email_clean,
            full_name=profile.full_name,
            activation_url=activation_url,
            expires_at=expires_at,
        )

        return profile, raw_token

    async def reinvite_invigilator(
        self,
        institution_id: UUID,
        invigilator_id: UUID,
        created_by_admin_id: UUID,
        base_url: str = "http://localhost:5173",
    ) -> tuple[InvigilatorProfile, str]:
        """Revoke prior pending invitations, issue a fresh token, and re-send invitation."""
        with self._db.session_scope() as session:
            cred_row = session.scalar(
                select(InvigilatorCredentialRow).where(
                    InvigilatorCredentialRow.id == invigilator_id,
                    InvigilatorCredentialRow.institution_id == institution_id,
                )
            )
            if not cred_row:
                raise ApiError("INVIGILATOR_NOT_FOUND", "Invigilator record not found", 404)

            if cred_row.status == "ACTIVE":
                raise ApiError(
                    "ACCOUNT_ALREADY_ACTIVE",
                    "This invigilator account is already active. Use password reset if credentials are lost.",
                    400,
                )

            now = datetime.now(UTC)

            # Mark all prior pending invitations as REVOKED
            prior_invites = session.scalars(
                select(InvigilatorInvitationRow).where(
                    InvigilatorInvitationRow.invigilator_credential_id == cred_row.id,
                    InvigilatorInvitationRow.status == "PENDING",
                )
            ).all()
            for inv in prior_invites:
                inv.status = "REVOKED"

            # Issue new invitation
            raw_token = secrets.token_urlsafe(32)
            token_hash = hashlib.sha256(raw_token.encode("utf-8")).hexdigest()
            expires_at = now + timedelta(hours=24)

            new_invite = InvigilatorInvitationRow(
                id=uuid4(),
                invigilator_credential_id=cred_row.id,
                institution_id=institution_id,
                email=cred_row.email,
                token_hash=token_hash,
                expires_at=expires_at,
                status="PENDING",
                created_by=created_by_admin_id,
                created_at=now,
            )
            session.add(new_invite)

            cred_row.status = "INVITED"
            cred_row.updated_at = now

            audit = AdminAuditLogRow(
                id=uuid4(),
                actor_id=created_by_admin_id,
                actor_email=None,
                action="invigilator.reinvited",
                status="SUCCESS",
                institution_id=institution_id,
                details={"target_email": cred_row.email, "new_expires_at": expires_at.isoformat()},
                created_at=now,
            )
            session.add(audit)
            session.flush()

            assigned_count = self._count_assigned_sessions(session, cred_row.id, cred_row.invigilator_id)
            profile = cred_row.to_pydantic(assigned_sessions_count=assigned_count)

        activation_url = f"{base_url}/accept-invitation?token={raw_token}"
        await self._email_service.send_invigilator_invitation(
            to_email=profile.email,
            full_name=profile.full_name,
            activation_url=activation_url,
            expires_at=expires_at,
        )

        return profile, raw_token

    def update_invigilator(
        self,
        institution_id: UUID,
        invigilator_id: UUID,
        data: UpdateInvigilatorRequest,
        actor_admin_id: UUID,
    ) -> InvigilatorProfile:
        """Update permitted profile fields (full_name, department, staff_number)."""
        with self._db.session_scope() as session:
            cred_row = session.scalar(
                select(InvigilatorCredentialRow).where(
                    InvigilatorCredentialRow.id == invigilator_id,
                    InvigilatorCredentialRow.institution_id == institution_id,
                )
            )
            if not cred_row:
                raise ApiError("INVIGILATOR_NOT_FOUND", "Invigilator record not found", 404)

            now = datetime.now(UTC)
            if data.full_name and data.full_name.strip():
                cred_row.full_name = data.full_name.strip()
            if data.department is not None:
                cred_row.department = data.department.strip()
            if data.staff_number and data.staff_number.strip():
                new_num = data.staff_number.strip()
                if new_num != cred_row.staff_number:
                    dup = session.scalar(
                        select(InvigilatorCredentialRow).where(
                            InvigilatorCredentialRow.institution_id == institution_id,
                            InvigilatorCredentialRow.staff_number == new_num,
                            InvigilatorCredentialRow.id != invigilator_id,
                        )
                    )
                    if dup:
                        raise ApiError("DUPLICATE_STAFF_NUMBER", "Staff number is already assigned.", 409)
                    cred_row.staff_number = new_num

            cred_row.updated_at = now

            # Sync linked demo_invigilator if exists
            if cred_row.invigilator_id:
                demo_row = session.get(DemoInvigilatorRow, cred_row.invigilator_id)
                if demo_row:
                    demo_row.full_name = cred_row.full_name
                    demo_row.department = cred_row.department or demo_row.department
                    demo_row.staff_number = cred_row.staff_number

            audit = AdminAuditLogRow(
                id=uuid4(),
                actor_id=actor_admin_id,
                actor_email=None,
                action="invigilator.profile_updated",
                status="SUCCESS",
                institution_id=institution_id,
                details={"target_email": cred_row.email, "updated_fields": data.model_dump(exclude_unset=True)},
                created_at=now,
            )
            session.add(audit)
            session.flush()

            assigned_count = self._count_assigned_sessions(session, cred_row.id, cred_row.invigilator_id)
            return cred_row.to_pydantic(assigned_sessions_count=assigned_count)

    async def set_invigilator_status(
        self,
        institution_id: UUID,
        invigilator_id: UUID,
        new_status: str,
        actor_admin_id: UUID,
    ) -> InvigilatorProfile:
        """Activate, deactivate, or suspend an invigilator account with global session revocation."""
        status_clean = new_status.upper().strip()
        if status_clean not in {"ACTIVE", "DISABLED", "SUSPENDED"}:
            raise ApiError("INVALID_STATUS", f"Invalid status '{new_status}'", 400)

        with self._db.session_scope() as session:
            cred_row = session.scalar(
                select(InvigilatorCredentialRow).where(
                    InvigilatorCredentialRow.id == invigilator_id,
                    InvigilatorCredentialRow.institution_id == institution_id,
                )
            )
            if not cred_row:
                raise ApiError("INVIGILATOR_NOT_FOUND", "Invigilator record not found", 404)

            # Cannot set to ACTIVE if password has not been configured
            if status_clean == "ACTIVE" and not cred_row.password_hash:
                raise ApiError(
                    "CANNOT_ACTIVATE_UNSET_ACCOUNT",
                    "Cannot activate account before the invigilator has accepted invitation and set a password.",
                    400,
                )

            now = datetime.now(UTC)
            cred_row.status = status_clean
            cred_row.updated_at = now
            if status_clean == "ACTIVE":
                cred_row.failed_attempts = 0
                cred_row.locked_until = None

            audit = AdminAuditLogRow(
                id=uuid4(),
                actor_id=actor_admin_id,
                actor_email=None,
                action=f"invigilator.status_{status_clean.lower()}",
                status="SUCCESS",
                institution_id=institution_id,
                details={"target_email": cred_row.email, "new_status": status_clean},
                created_at=now,
            )
            session.add(audit)
            session.flush()

            assigned_count = self._count_assigned_sessions(session, cred_row.id, cred_row.invigilator_id)
            profile = cred_row.to_pydantic(assigned_sessions_count=assigned_count)

        # If disabling or suspending, revoke active sessions across all workers
        if status_clean in {"DISABLED", "SUSPENDED"}:
            from neuroproctor.modules.identity.store import DatabaseIdentityStore
            store = DatabaseIdentityStore()
            await store.delete_subject_sessions("neuroproctor:local", str(profile.id))
            await store.delete_subject_sessions("neuroproctor:local", profile.email)

        return profile

    # -------------------------------------------------------------------------
    # Invitation Acceptance & Password Configuration (Public Onboarding)
    # -------------------------------------------------------------------------

    def get_invitation_details(self, raw_token: str) -> InvitationDetailsResponse:
        """Verify invitation token validity and return onboarding details."""
        token_hash = hashlib.sha256(raw_token.strip().encode("utf-8")).hexdigest()
        now = datetime.now(UTC)

        with self._db.session_scope() as session:
            invitation = session.scalar(
                select(InvigilatorInvitationRow).where(InvigilatorInvitationRow.token_hash == token_hash)
            )
            if not invitation:
                raise ApiError("INVITATION_INVALID", "Invalid or unrecognized invitation token.", 404)

            if invitation.status == "ACCEPTED":
                raise ApiError("INVITATION_ALREADY_USED", "This invitation token has already been accepted.", 400)

            if invitation.status == "REVOKED":
                raise ApiError("INVITATION_REVOKED", "This invitation has been revoked. Contact your administrator.", 400)

            # Ensure invitation.expires_at is timezone-aware
            exp = invitation.expires_at
            if exp.tzinfo is None:
                exp = exp.replace(tzinfo=UTC)

            if exp <= now:
                invitation.status = "EXPIRED"
                raise ApiError("INVITATION_EXPIRED", "This invitation token has expired.", 400)

            cred_row = session.get(InvigilatorCredentialRow, invitation.invigilator_credential_id)
            if not cred_row:
                raise ApiError("INVIGILATOR_NOT_FOUND", "Associated invigilator record not found.", 404)

            return InvitationDetailsResponse(
                email=cred_row.email,
                full_name=cred_row.full_name,
                institution_id=cred_row.institution_id,
                expires_at=exp,
                status=invitation.status,
            )

    async def accept_invitation(self, raw_token: str, password: str) -> InvigilatorProfile:
        """Validate token, apply Argon2id hash to chosen password, and activate account."""
        token_hash = hashlib.sha256(raw_token.strip().encode("utf-8")).hexdigest()
        now = datetime.now(UTC)

        # Validate password complexity
        is_valid, err_msg = validate_password_strength(password)
        if not is_valid:
            raise ApiError("WEAK_PASSWORD", err_msg or "Password does not meet complexity requirements.", 400)

        hashed = hash_password(password)

        with self._db.session_scope() as session:
            invitation = session.scalar(
                select(InvigilatorInvitationRow).where(InvigilatorInvitationRow.token_hash == token_hash)
            )
            if not invitation:
                raise ApiError("INVITATION_INVALID", "Invalid invitation token.", 404)

            if invitation.status == "ACCEPTED":
                raise ApiError("INVITATION_ALREADY_USED", "This invitation token has already been accepted.", 400)

            if invitation.status == "REVOKED":
                raise ApiError("INVITATION_REVOKED", "This invitation has been revoked.", 400)

            exp = invitation.expires_at
            if exp.tzinfo is None:
                exp = exp.replace(tzinfo=UTC)

            if exp <= now:
                invitation.status = "EXPIRED"
                raise ApiError("INVITATION_EXPIRED", "This invitation token has expired.", 400)

            cred_row = session.get(InvigilatorCredentialRow, invitation.invigilator_credential_id)
            if not cred_row:
                raise ApiError("INVIGILATOR_NOT_FOUND", "Associated invigilator record not found.", 404)

            # Update credentials
            cred_row.password_hash = hashed
            cred_row.status = "ACTIVE"
            cred_row.failed_attempts = 0
            cred_row.locked_until = None
            cred_row.updated_at = now

            # Update invitation status
            invitation.status = "ACCEPTED"
            invitation.accepted_at = now

            audit = AdminAuditLogRow(
                id=uuid4(),
                actor_id=cred_row.id,
                actor_email=cred_row.email,
                action="invigilator.invitation_accepted",
                status="SUCCESS",
                institution_id=cred_row.institution_id,
                details={"status": "ACTIVE", "activated_at": now.isoformat()},
                created_at=now,
            )
            session.add(audit)
            session.flush()

            assigned_count = self._count_assigned_sessions(session, cred_row.id, cred_row.invigilator_id)
            return cred_row.to_pydantic(assigned_sessions_count=assigned_count)

    # -------------------------------------------------------------------------
    # Password Reset & Self-Service
    # -------------------------------------------------------------------------

    def change_password(
        self,
        invigilator_id: UUID,
        current_password: str,
        new_password: str,
    ) -> None:
        """Allow active invigilator to change their password."""
        is_valid, err_msg = validate_password_strength(new_password)
        if not is_valid:
            raise ApiError("WEAK_PASSWORD", err_msg or "Password does not meet complexity requirements.", 400)

        with self._db.session_scope() as session:
            cred_row = session.get(InvigilatorCredentialRow, invigilator_id)
            if not cred_row or not cred_row.password_hash:
                raise ApiError("INVALID_CREDENTIALS", "Invalid credentials.", 401)

            if not verify_password(current_password, cred_row.password_hash):
                raise ApiError("INVALID_CREDENTIALS", "Current password is incorrect.", 401)

            now = datetime.now(UTC)
            cred_row.password_hash = hash_password(new_password)
            cred_row.failed_attempts = 0
            cred_row.locked_until = None
            cred_row.updated_at = now

            audit = AdminAuditLogRow(
                id=uuid4(),
                actor_id=cred_row.id,
                actor_email=cred_row.email,
                action="invigilator.password_changed",
                status="SUCCESS",
                institution_id=cred_row.institution_id,
                details={"changed_at": now.isoformat()},
                created_at=now,
            )
            session.add(audit)

    def reset_invigilator_password(
        self,
        institution_id: UUID,
        invigilator_id: UUID,
        new_password: str,
        actor_admin_id: UUID,
        actor_admin_email: str,
        client_ip: str | None = None,
    ) -> InvigilatorProfile:
        """Administrative password reset for an invigilator account.

        Strictly initiated by authorized University Administrator.
        Audit log strictly records the admin principal as actor and invigilator as target.
        """
        is_valid, err_msg = validate_password_strength(new_password)
        if not is_valid:
            raise ApiError("WEAK_PASSWORD", err_msg or "Password does not meet complexity requirements.", 400)

        with self._db.session_scope() as session:
            cred_row = session.scalar(
                select(InvigilatorCredentialRow).where(
                    InvigilatorCredentialRow.id == invigilator_id,
                    InvigilatorCredentialRow.institution_id == institution_id,
                )
            )
            if not cred_row:
                raise ApiError("INVIGILATOR_NOT_FOUND", "Invigilator record not found", 404)

            now = datetime.now(UTC)
            cred_row.password_hash = hash_password(new_password)
            cred_row.status = "ACTIVE"
            cred_row.failed_attempts = 0
            cred_row.locked_until = None
            cred_row.updated_at = now

            audit = AdminAuditLogRow(
                id=uuid4(),
                actor_id=actor_admin_id,
                actor_email=actor_admin_email,
                action="auth.invigilator_password_reset",
                status="SUCCESS",
                institution_id=institution_id,
                client_ip=client_ip,
                details={
                    "action": "admin_reset_invigilator_password",
                    "target_invigilator_id": str(cred_row.id),
                    "target_email": cred_row.email,
                    "target_status": cred_row.status,
                },
                created_at=now,
            )
            session.add(audit)
            session.flush()

            assigned_count = self._count_assigned_sessions(session, cred_row.id, cred_row.invigilator_id)
            return cred_row.to_pydantic(assigned_sessions_count=assigned_count)

    # -------------------------------------------------------------------------
    # Assignment-Level Queries & Validation
    # -------------------------------------------------------------------------

    def get_assigned_session_references(
        self,
        institution_id: UUID,
        invigilator_email: str,
    ) -> list[dict[str, Any]]:
        """Retrieve all examination sessions explicitly assigned to this invigilator."""
        with self._db.session_scope() as session:
            cred = session.scalar(
                select(InvigilatorCredentialRow).where(
                    InvigilatorCredentialRow.institution_id == institution_id,
                    func.lower(InvigilatorCredentialRow.email) == invigilator_email.lower().strip(),
                )
            )
            if not cred:
                return []

            target_ids = [cred.id]
            if cred.invigilator_id:
                target_ids.append(cred.invigilator_id)

            results: list[dict[str, Any]] = []

            # 1. Group sessions
            group_rows = session.scalars(
                select(DemoGroupSessionRow).where(
                    DemoGroupSessionRow.institution_id == institution_id,
                    DemoGroupSessionRow.primary_invigilator_id.in_(target_ids),
                ).order_by(DemoGroupSessionRow.scheduled_start.desc())
            ).all()

            for g in group_rows:
                results.append({
                    "id": str(g.id),
                    "session_code": g.session_code,
                    "title": g.title,
                    "exam_id": str(g.exam_id),
                    "exam_title": g.exam_title,
                    "course_code": g.course_code,
                    "type": "group",
                    "status": g.status,
                    "scheduled_start": g.scheduled_start.isoformat() if g.scheduled_start else None,
                    "scheduled_end": g.scheduled_end.isoformat() if g.scheduled_end else None,
                    "duration_minutes": g.duration_minutes,
                })

            # 2. Individual demo sessions
            demo_rows = session.scalars(
                select(DemoSessionRow).where(
                    DemoSessionRow.institution_id == institution_id,
                    DemoSessionRow.invigilator_id.in_(target_ids),
                ).order_by(DemoSessionRow.start_time.desc())
            ).all()

            for d in demo_rows:
                results.append({
                    "id": str(d.id),
                    "session_code": d.session_code,
                    "title": f"{d.exam_title} - {d.student_name}",
                    "exam_id": str(d.exam_id),
                    "exam_title": d.exam_title,
                    "course_code": d.course_code,
                    "student_name": d.student_name,
                    "student_number": d.student_number,
                    "type": "individual",
                    "status": d.status,
                    "scheduled_start": d.start_time.isoformat() if d.start_time else None,
                    "scheduled_end": d.end_time.isoformat() if d.end_time else None,
                    "duration_minutes": int(d.duration_seconds // 60),
                })

            return results

    def is_invigilator_assigned_to_session(
        self,
        invigilator_email: str,
        session_identifier: str | UUID,
        institution_id: UUID,
    ) -> bool:
        """Cryptographically trusted check: is this invigilator assigned to this session?"""
        with self._db.session_scope() as session:
            cred = session.scalar(
                select(InvigilatorCredentialRow).where(
                    InvigilatorCredentialRow.institution_id == institution_id,
                    func.lower(InvigilatorCredentialRow.email) == invigilator_email.lower().strip(),
                )
            )
            if not cred:
                return False

            target_ids = [cred.id]
            if cred.invigilator_id:
                target_ids.append(cred.invigilator_id)

            sess_str = str(session_identifier).strip()

            # Check group_sessions by id or session_code
            gs = session.scalar(
                select(DemoGroupSessionRow).where(
                    DemoGroupSessionRow.institution_id == institution_id,
                    or_(
                        func.cast(DemoGroupSessionRow.id, String) == sess_str,
                        DemoGroupSessionRow.session_code == sess_str,
                    ),
                )
            )
            if gs:
                return gs.primary_invigilator_id in target_ids

            # Check demo_sessions by id or session_code
            ds = session.scalar(
                select(DemoSessionRow).where(
                    DemoSessionRow.institution_id == institution_id,
                    or_(
                        func.cast(DemoSessionRow.id, String) == sess_str,
                        DemoSessionRow.session_code == sess_str,
                    ),
                )
            )
            if ds:
                return ds.invigilator_id in target_ids

            return False
