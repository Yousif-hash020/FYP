from __future__ import annotations

import time
from collections.abc import AsyncIterator
from contextlib import AbstractAsyncContextManager, asynccontextmanager
from typing import Protocol
from uuid import UUID, uuid4

from sqlalchemy import select, text
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker

from neuroproctor.common.errors import ApiError
from neuroproctor.modules.authorization.models import (
    Assignment,
    AssignmentRow,
    AuditRecord,
    AuditRow,
    GrantRequest,
    Principal,
    PrincipalRow,
    PrincipalStatus,
    Role,
    ScopeType,
    TenantRow,
    identity_key,
)
from neuroproctor.modules.authorization.policy import Action, Resource, require
from neuroproctor.modules.authorization.scopes import ScopeResolver
from neuroproctor.modules.identity.models import UserSession


class AuthorizationTransaction(Protocol):
    principal: Principal
    assignments: list[Assignment]
    session: AsyncSession

    async def record_attempt_audit(
        self,
        action: str,
        attempt_id: UUID,
        exam_id: UUID,
        owner_id: UUID,
        request_id: UUID,
        *,
        staff: bool,
    ) -> None: ...

    async def exam_eligibility(self, principal_id: UUID, role: Role, exam_id: UUID) -> None: ...
    async def exam_scope_active(self, principal_id: UUID, exam_id: UUID) -> None: ...
    async def exam_invigilator(
        self, principal_id: UUID, exam_id: UUID, remove: bool, request_id: UUID
    ) -> None: ...
    async def record_exam_audit(self, action: str, exam_id: UUID, request_id: UUID) -> None: ...

    async def provision_identity(
        self, issuer: str, subject: str, request_id: UUID
    ) -> Principal: ...
    async def record_audit(self, action: str, object_id: UUID, request_id: UUID) -> None: ...
    async def record_access_audit(self, action: str, owner_id: UUID, request_id: UUID) -> None: ...

    async def read_principal(self, principal_id: UUID) -> Principal: ...
    async def list_assignments(
        self, principal_id: UUID, offset: int, limit: int
    ) -> list[Assignment]: ...
    async def grant(self, request: GrantRequest, request_id: UUID) -> Assignment: ...
    async def revoke(self, assignment_id: UUID, request_id: UUID) -> None: ...
    async def set_status(
        self,
        principal_id: UUID,
        status: PrincipalStatus,
        request_id: UUID,
    ) -> Principal: ...
    async def audit(self, offset: int, limit: int) -> list[AuditRecord]: ...


class AuthorizationRepository(Protocol):
    async def identity_epoch(self, issuer: str, subject: str) -> int | None: ...

    async def identity_is_active(self, current: UserSession) -> bool: ...

    def transaction(
        self,
        current: UserSession,
        *,
        write: bool = False,
    ) -> AbstractAsyncContextManager[AuthorizationTransaction]: ...


def principal_dto(row: PrincipalRow) -> Principal:
    return Principal(
        id=row.id, institution_id=row.institution_id, status=PrincipalStatus(row.status)
    )


def assignment_dto(row: AssignmentRow) -> Assignment:
    return Assignment(
        id=row.id,
        institution_id=row.institution_id,
        principal_id=row.principal_id,
        role=Role(row.role),
        scope_type=ScopeType(row.scope_type),
        scope_id=row.scope_id,
    )


class SQLAuthorizationTransaction:
    def __init__(
        self,
        session: AsyncSession,
        principal: Principal,
        assignments: list[Assignment],
        scope_resolver: ScopeResolver | None = None,
    ):
        self.session = session
        self.principal = principal
        self.assignments = assignments
        self.scope_resolver = scope_resolver

    def exam_resource(self, exam_id: UUID) -> Resource:
        return Resource(institution_id=self.principal.institution_id, id=exam_id, exam_id=exam_id)

    async def record_attempt_audit(
        self,
        action: str,
        attempt_id: UUID,
        exam_id: UUID,
        owner_id: UUID,
        request_id: UUID,
        *,
        staff: bool,
    ) -> None:
        allowed = {
            "attempt.read",
            "attempt.list",
            "attempt.history",
            "attempt.created",
            "attempt.check_in",
            "attempt.acknowledge",
            "attempt.ready",
            "attempt.start",
            "attempt.heartbeat",
            "attempt.disconnect",
            "attempt.rejoin",
            "attempt.submit",
            "attempt.approve_alternative",
            "attempt.recover",
            "attempt.end",
            "attempt.clock",
            "media.issued",
            "media.read",
            "media.joined",
            "media.revoked",
            "attempt.live_request_created",
            "attempt.live_request_read",
            "attempt.live_request_acknowledged",
        }
        if action not in allowed:
            raise ValueError("Unsupported attempt audit action")
        require(
            self.principal,
            self.assignments,
            Action.EXAM_READ if staff else Action.ATTEMPT_PARTICIPATE,
            Resource(
                institution_id=self.principal.institution_id,
                id=attempt_id,
                attempt_id=attempt_id,
                exam_id=exam_id,
                owner_id=owner_id,
            ),
        )
        self.session.add(
            AuditRow(
                institution_id=self.principal.institution_id,
                actor_id=self.principal.id,
                action=action,
                object_id=attempt_id,
                request_id=request_id,
            )
        )
        await self.session.flush()

    async def exam_eligibility(self, principal_id: UUID, role: Role, exam_id: UUID) -> None:
        require(self.principal, self.assignments, Action.EXAM_MANAGE, self.exam_resource(exam_id))
        if role not in {Role.STUDENT, Role.INVIGILATOR}:
            raise ValueError("Unsupported exam participant role")
        target = await self._target(principal_id)
        scope = (AssignmentRow.scope_type == ScopeType.INSTITUTION) & (
            AssignmentRow.scope_id == self.principal.institution_id
        )
        if role == Role.STUDENT:
            scope = scope | (
                (AssignmentRow.scope_type == ScopeType.EXAM) & (AssignmentRow.scope_id == exam_id)
            )
        assigned = await self.session.scalar(
            select(AssignmentRow.id).where(
                AssignmentRow.institution_id == self.principal.institution_id,
                AssignmentRow.principal_id == principal_id,
                AssignmentRow.role == role,
                scope,
                AssignmentRow.revoked.is_(False),
            )
        )
        if target.status != PrincipalStatus.ACTIVE or assigned is None:
            raise ApiError("PRINCIPAL_NOT_ELIGIBLE", "Current role or status is not eligible", 409)

    async def exam_invigilator(
        self, principal_id: UUID, exam_id: UUID, remove: bool, request_id: UUID
    ) -> None:
        require(self.principal, self.assignments, Action.EXAM_MANAGE, self.exam_resource(exam_id))
        if not remove:
            await self.exam_eligibility(principal_id, Role.INVIGILATOR, exam_id)
            if self.scope_resolver is None or not await self.scope_resolver.available(
                self.session, self.principal.institution_id, "exam", exam_id
            ):
                raise ApiError("SCOPE_NOT_AVAILABLE", "Resource scope is not available", 409)
        row = await self.session.scalar(
            select(AssignmentRow).where(
                AssignmentRow.institution_id == self.principal.institution_id,
                AssignmentRow.principal_id == principal_id,
                AssignmentRow.role == Role.INVIGILATOR,
                AssignmentRow.scope_type == ScopeType.EXAM,
                AssignmentRow.scope_id == exam_id,
            )
        )
        if row is None and not remove:
            row = AssignmentRow(
                institution_id=self.principal.institution_id,
                principal_id=principal_id,
                role=Role.INVIGILATOR,
                scope_type=ScopeType.EXAM,
                scope_id=exam_id,
            )
            self.session.add(row)
        elif row is not None:
            row.revoked = remove
        self._audit(
            "exam.invigilator_scope.revoked" if remove else "exam.invigilator_scope.granted",
            exam_id,
            request_id,
        )

    async def exam_scope_active(self, principal_id: UUID, exam_id: UUID) -> None:
        require(self.principal, self.assignments, Action.EXAM_MANAGE, self.exam_resource(exam_id))
        assignment = await self.session.scalar(
            select(AssignmentRow.id).where(
                AssignmentRow.institution_id == self.principal.institution_id,
                AssignmentRow.principal_id == principal_id,
                AssignmentRow.role == Role.INVIGILATOR,
                AssignmentRow.scope_type == ScopeType.EXAM,
                AssignmentRow.scope_id == exam_id,
                AssignmentRow.revoked.is_(False),
            )
        )
        if assignment is None:
            raise ApiError("PRINCIPAL_NOT_ELIGIBLE", "Current role or status is not eligible", 409)

    async def record_exam_audit(self, action: str, exam_id: UUID, request_id: UUID) -> None:
        read = action in {"exam.read", "exam.list", "exam.policy.read", "exam.participants.read"}
        require(
            self.principal,
            self.assignments,
            Action.EXAM_READ if read else Action.EXAM_MANAGE,
            self.exam_resource(exam_id),
        )
        if not action.startswith("exam.") or len(action) > 64:
            raise ValueError("Unsupported exam audit action")
        self._audit(action, exam_id, request_id)

    async def provision_identity(self, issuer: str, subject: str, request_id: UUID) -> Principal:
        self.require_admin(Action.DIRECTORY_MANAGE)
        key = identity_key(issuer, subject)
        existing = await self.session.scalar(
            select(PrincipalRow).where(
                PrincipalRow.institution_id == self.principal.institution_id,
                PrincipalRow.identity_key == key,
            )
        )
        if existing is not None:
            if existing.status != PrincipalStatus.ACTIVE:
                raise ApiError("PRINCIPAL_DISABLED", "Target principal is disabled", 409)
            self._audit("principal.profile_linked", existing.id, request_id)
            return principal_dto(existing)
        row = PrincipalRow(
            institution_id=self.principal.institution_id,
            identity_key=key,
        )
        self.session.add(row)
        await self.session.flush()
        self._audit("principal.provisioned", row.id, request_id)
        return principal_dto(row)

    async def record_audit(self, action: str, object_id: UUID, request_id: UUID) -> None:
        # Public atomic audit port for privileged business-domain infrastructure.
        self.require_admin(Action.DIRECTORY_MANAGE)
        if not action.startswith("directory.") or len(action) > 64:
            raise ValueError("Unsupported directory audit action")
        self._audit(action, object_id, request_id)

    async def record_access_audit(self, action: str, owner_id: UUID, request_id: UUID) -> None:
        require(
            self.principal,
            self.assignments,
            Action.PRINCIPAL_READ,
            self.resource(owner_id, owner_id=owner_id),
        )
        if action not in {"directory.person.read", "directory.support.read"}:
            raise ValueError("Unsupported directory read audit action")
        self._audit(action, owner_id, request_id)

    def resource(self, object_id: UUID, *, owner_id: UUID | None = None) -> Resource:
        return Resource(
            institution_id=self.principal.institution_id, id=object_id, owner_id=owner_id
        )

    def require_admin(self, action: Action) -> None:
        require(
            self.principal, self.assignments, action, self.resource(self.principal.institution_id)
        )

    async def _target(self, principal_id: UUID) -> PrincipalRow:
        row = await self.session.scalar(
            select(PrincipalRow).where(
                PrincipalRow.id == principal_id,
                PrincipalRow.institution_id == self.principal.institution_id,
            )
        )
        if row is None:
            raise ApiError("RESOURCE_NOT_FOUND", "Resource is not available", 404)
        return row

    async def read_principal(self, principal_id: UUID) -> Principal:
        # Check permission before lookup to avoid an unauthorized existence oracle.
        require(
            self.principal,
            self.assignments,
            Action.PRINCIPAL_READ,
            self.resource(principal_id, owner_id=principal_id),
        )
        return principal_dto(await self._target(principal_id))

    async def list_assignments(
        self, principal_id: UUID, offset: int, limit: int
    ) -> list[Assignment]:
        await self.read_principal(principal_id)
        rows = await self.session.scalars(
            select(AssignmentRow)
            .where(
                AssignmentRow.institution_id == self.principal.institution_id,
                AssignmentRow.principal_id == principal_id,
                AssignmentRow.revoked.is_(False),
            )
            .order_by(AssignmentRow.created_at, AssignmentRow.id)
            .offset(offset)
            .limit(limit)
        )
        return [assignment_dto(row) for row in rows]

    def _audit(self, action: str, object_id: UUID, request_id: UUID) -> None:
        self.session.add(
            AuditRow(
                institution_id=self.principal.institution_id,
                actor_id=self.principal.id,
                action=action,
                object_id=object_id,
                request_id=request_id,
            )
        )

    async def grant(self, request: GrantRequest, request_id: UUID) -> Assignment:
        self.require_admin(Action.ROLE_MANAGE)
        target = await self._target(request.principal_id)
        if target.status != PrincipalStatus.ACTIVE:
            raise ApiError("PRINCIPAL_DISABLED", "Target principal is disabled", 409)
        if request.scope_type == ScopeType.INSTITUTION:
            if request.scope_id != self.principal.institution_id:
                raise ApiError("AUTHORIZATION_DENIED", "Access is not permitted", 403)
        else:
            if self.scope_resolver is None or not await self.scope_resolver.available(
                self.session,
                self.principal.institution_id,
                str(request.scope_type),
                request.scope_id,
            ):
                raise ApiError("SCOPE_NOT_AVAILABLE", "Resource scope is not available", 409)
        row = await self.session.scalar(
            select(AssignmentRow).where(
                AssignmentRow.institution_id == self.principal.institution_id,
                AssignmentRow.principal_id == request.principal_id,
                AssignmentRow.role == request.role,
                AssignmentRow.scope_type == request.scope_type,
                AssignmentRow.scope_id == request.scope_id,
            )
        )
        if row is not None and not row.revoked:
            raise ApiError("ASSIGNMENT_EXISTS", "Assignment already exists", 409)
        if row is None:
            row = AssignmentRow(
                institution_id=self.principal.institution_id,
                principal_id=request.principal_id,
                role=request.role,
                scope_type=request.scope_type,
                scope_id=request.scope_id,
            )
            self.session.add(row)
        else:
            row.revoked = False
        await self.session.flush()
        self._audit("role.granted", row.id, request_id)
        return assignment_dto(row)

    async def _protect_last_admin(
        self, target_id: UUID, *, assignment_id: UUID | None = None
    ) -> None:
        rows = list(
            await self.session.scalars(
                select(AssignmentRow)
                .join(
                    PrincipalRow,
                    (PrincipalRow.id == AssignmentRow.principal_id)
                    & (PrincipalRow.institution_id == AssignmentRow.institution_id),
                )
                .where(
                    AssignmentRow.institution_id == self.principal.institution_id,
                    AssignmentRow.role == Role.UNIVERSITY_ADMIN,
                    AssignmentRow.scope_type == ScopeType.INSTITUTION,
                    AssignmentRow.scope_id == self.principal.institution_id,
                    AssignmentRow.revoked.is_(False),
                    PrincipalRow.status == PrincipalStatus.ACTIVE,
                )
            )
        )
        remaining = [
            r
            for r in rows
            if (r.id != assignment_id if assignment_id is not None else r.principal_id != target_id)
        ]
        if rows and not remaining:
            raise ApiError(
                "LAST_ADMIN_REQUIRED", "An active university administrator must remain", 409
            )

    async def revoke(self, assignment_id: UUID, request_id: UUID) -> None:
        self.require_admin(Action.ROLE_MANAGE)
        row = await self.session.scalar(
            select(AssignmentRow).where(
                AssignmentRow.id == assignment_id,
                AssignmentRow.institution_id == self.principal.institution_id,
                AssignmentRow.revoked.is_(False),
            )
        )
        if row is None:
            raise ApiError("RESOURCE_NOT_FOUND", "Resource is not available", 404)
        if row.role == Role.UNIVERSITY_ADMIN:
            await self._protect_last_admin(row.principal_id, assignment_id=row.id)
        row.revoked = True
        self._audit("role.revoked", row.id, request_id)

    async def set_status(
        self,
        principal_id: UUID,
        status: PrincipalStatus,
        request_id: UUID,
    ) -> Principal:
        self.require_admin(Action.STATUS_MANAGE)
        row = await self._target(principal_id)
        if status == PrincipalStatus.DISABLED and row.status != PrincipalStatus.DISABLED:
            await self._protect_last_admin(principal_id)
        if row.status != status:
            row.sessions_revoked_before_ms = time.time_ns() // 1_000_000
            row.sessions_epoch += 1
        row.status = status
        self._audit(f"principal.{status}", row.id, request_id)
        return principal_dto(row)

    async def audit(self, offset: int, limit: int) -> list[AuditRecord]:
        self.require_admin(Action.AUDIT_READ)
        rows = await self.session.scalars(
            select(AuditRow)
            .where(
                AuditRow.institution_id == self.principal.institution_id,
            )
            .order_by(AuditRow.created_at, AuditRow.id)
            .offset(offset)
            .limit(limit)
        )
        return [
            AuditRecord(
                id=r.id,
                institution_id=r.institution_id,
                actor_id=r.actor_id,
                action=r.action,
                object_id=r.object_id,
                request_id=r.request_id,
                created_at=r.created_at,
            )
            for r in rows
        ]


class SQLAuthorizationRepository:
    def __init__(self, engine: AsyncEngine):
        self.engine = engine
        self.sessions = async_sessionmaker(engine, expire_on_commit=False)
        self.scope_resolver: ScopeResolver | None = None

    async def _safe_set_config(self, session: AsyncSession, key: str, value: str) -> None:
        if self.engine.dialect.name == "postgresql":
            await session.execute(text(f"SELECT set_config('{key}', :val, true)"), {"val": value})

    async def identity_epoch(self, issuer: str, subject: str) -> int | None:
        if issuer == "neuroproctor:local":
            return 0
        try:
            key = identity_key(issuer, subject)
            async with self.sessions() as session, session.begin():
                await self._safe_set_config(session, "np.identity_key", key)
                principal = await session.scalar(
                    select(PrincipalRow).where(PrincipalRow.identity_key == key)
                )
                if principal is None:
                    return None
                if principal.status != PrincipalStatus.ACTIVE:
                    raise ApiError("IDENTITY_DEACTIVATED", "Institutional access is inactive", 401)
                return principal.sessions_epoch
        except (SQLAlchemyError, OSError, TimeoutError):
            raise ApiError(
                "AUTHORIZATION_UNAVAILABLE", "Institutional access is temporarily unavailable", 503
            ) from None

    async def identity_is_active(self, current: UserSession) -> bool:
        if current.issuer == "neuroproctor:ai_service" or current.role == "ai_service":
            return True

        if current.issuer == "neuroproctor:local":
            from neuroproctor.modules.identity.admin_service import AdminAuthService
            admin = AdminAuthService().get_admin_by_email(current.email) if current.email else None
            if admin is not None:
                return admin.status == "active"

            from sqlalchemy import String, func, or_, select
            from neuroproctor.modules.demo_university.persistence import DatabaseManager
            from neuroproctor.modules.invigilators.models import InvigilatorCredentialRow

            db = DatabaseManager.get_instance()
            with db.session_scope() as sync_session:
                invig = sync_session.scalar(
                    select(InvigilatorCredentialRow).where(
                        or_(
                            func.lower(InvigilatorCredentialRow.email) == (current.email or "").lower().strip(),
                            func.cast(InvigilatorCredentialRow.id, String) == str(current.subject),
                        )
                    )
                )
                if invig is not None:
                    return invig.status == "ACTIVE"
            return False
        try:
            key = identity_key(current.issuer, current.subject)
            async with self.sessions() as session, session.begin():
                await self._safe_set_config(session, "np.identity_key", key)
                principal = await session.scalar(
                    select(PrincipalRow).where(PrincipalRow.identity_key == key)
                )
                # Authentication and provisioning are separate: a new identity may
                # sign in to the access-status page, but has no resource privileges.
                return principal is None or (
                    principal.status == PrincipalStatus.ACTIVE
                    and current.session_epoch == principal.sessions_epoch
                )
        except (SQLAlchemyError, OSError, TimeoutError):
            raise ApiError(
                "AUTHORIZATION_UNAVAILABLE", "Institutional access is temporarily unavailable", 503
            ) from None

    @asynccontextmanager
    async def transaction(
        self,
        current: UserSession,
        *,
        write: bool = False,
    ) -> AsyncIterator[AuthorizationTransaction]:
        if current.issuer == "neuroproctor:ai_service" or current.role == "ai_service":
            principal = Principal(
                id=UUID("00000000-0000-0000-0000-0000000000a1"),
                institution_id=current.institution_id,
                status=PrincipalStatus.ACTIVE,
            )
            assignments = [
                Assignment(
                    id=UUID("00000000-0000-0000-0000-0000000000a2"),
                    principal_id=principal.id,
                    institution_id=current.institution_id,
                    role=Role.UNIVERSITY_ADMIN,
                    scope_type=ScopeType.INSTITUTION,
                    scope_id=current.institution_id,
                )
            ]
            async with self.sessions() as session:
                yield SQLAuthorizationTransaction(
                    session,
                    principal,
                    assignments,
                    self.scope_resolver,
                )
            return

        if current.issuer == "neuroproctor:local":
            from neuroproctor.modules.identity.admin_service import AdminAuthService
            admin = AdminAuthService().get_admin_by_email(current.email) if current.email else None
            if admin is not None:
                if admin.status != "active":
                    raise ApiError("PRINCIPAL_DISABLED", "Institutional access is disabled", 403)
                principal = Principal(
                    id=admin.id,
                    institution_id=admin.institution_id,
                    status=PrincipalStatus.ACTIVE,
                )
                assignments = [
                    Assignment(
                        id=admin.id,
                        principal_id=admin.id,
                        institution_id=admin.institution_id,
                        role=Role(admin.role),
                        scope_type=ScopeType.INSTITUTION,
                        scope_id=admin.institution_id,
                    )
                ]
                async with self.sessions() as session:
                    yield SQLAuthorizationTransaction(
                        session,
                        principal,
                        assignments,
                        self.scope_resolver,
                    )
                return

            from neuroproctor.modules.invigilators.service import InvigilatorService
            invig_service = InvigilatorService()
            invigilator = invig_service.get_invigilator_by_email(current.email) if current.email else None
            if invigilator is not None:
                if invigilator.status.upper() not in ("ACTIVE", "INVITED", "PENDING_ACTIVATION"):
                    raise ApiError("PRINCIPAL_DISABLED", "Institutional access is disabled", 403)
                principal = Principal(
                    id=invigilator.id,
                    institution_id=invigilator.institution_id,
                    status=PrincipalStatus.ACTIVE,
                )
                assignments = [
                    Assignment(
                        id=invigilator.id,
                        principal_id=invigilator.id,
                        institution_id=invigilator.institution_id,
                        role=Role.INVIGILATOR,
                        scope_type=ScopeType.INSTITUTION,
                        scope_id=invigilator.institution_id,
                    )
                ]
                # Populate exam-level scopes for all sessions assigned to this invigilator
                try:
                    assigned_refs = invig_service.get_assigned_session_references(
                        invigilator.institution_id, invigilator.email
                    )
                    seen_exams = set()
                    for ref in assigned_refs:
                        eid_str = ref.get("exam_id")
                        if eid_str and eid_str not in seen_exams:
                            seen_exams.add(eid_str)
                            try:
                                eid = UUID(str(eid_str))
                                assignments.append(
                                    Assignment(
                                        id=uuid4(),
                                        principal_id=invigilator.id,
                                        institution_id=invigilator.institution_id,
                                        role=Role.INVIGILATOR,
                                        scope_type=ScopeType.EXAM,
                                        scope_id=eid,
                                    )
                                )
                            except (ValueError, TypeError):
                                pass
                except Exception:
                    pass

                async with self.sessions() as session:
                    yield SQLAuthorizationTransaction(
                        session,
                        principal,
                        assignments,
                        self.scope_resolver,
                    )
                return

            raise ApiError(
                "PRINCIPAL_NOT_PROVISIONED", "Institutional access is not provisioned", 403
            )

        try:
            async with self.sessions() as session, session.begin():
                await self._safe_set_config(
                    session, "np.identity_key", identity_key(current.issuer, current.subject)
                )
                tenant_id = await session.scalar(
                    select(PrincipalRow.institution_id).where(
                        PrincipalRow.identity_key == identity_key(current.issuer, current.subject),
                    )
                )
                if tenant_id is None:
                    raise ApiError(
                        "PRINCIPAL_NOT_PROVISIONED", "Institutional access is not provisioned", 403
                    )
                await self._safe_set_config(session, "np.institution_id", str(tenant_id))
                if write:
                    # Serialize privilege changes per tenant and re-read actor status
                    # after this lock, so concurrent revocations cannot authorize writes.
                    await session.scalar(
                        select(TenantRow).where(TenantRow.id == tenant_id).with_for_update()
                    )
                row = await session.scalar(
                    select(PrincipalRow).where(
                        PrincipalRow.identity_key == identity_key(current.issuer, current.subject),
                        PrincipalRow.institution_id == tenant_id,
                    )
                )
                if row is None or row.status != PrincipalStatus.ACTIVE:
                    raise ApiError("PRINCIPAL_DISABLED", "Institutional access is disabled", 403)
                if current.session_epoch != row.sessions_epoch:
                    raise ApiError("IDENTITY_DEACTIVATED", "Institutional access is inactive", 401)
                roles = await session.scalars(
                    select(AssignmentRow)
                    .where(
                        AssignmentRow.institution_id == tenant_id,
                        AssignmentRow.principal_id == row.id,
                        AssignmentRow.revoked.is_(False),
                    )
                    .order_by(AssignmentRow.id)
                )
                yield SQLAuthorizationTransaction(
                    session,
                    principal_dto(row),
                    [assignment_dto(r) for r in roles],
                    self.scope_resolver,
                )
        except IntegrityError:
            raise ApiError(
                "RESOURCE_CONFLICT", "A conflicting record already exists", 409
            ) from None
        except (SQLAlchemyError, OSError, TimeoutError):
            # No database details/DSN leakage; no fallback to stale cached privileges.
            raise ApiError(
                "AUTHORIZATION_UNAVAILABLE", "Institutional access is temporarily unavailable", 503
            ) from None
