"""Minimal typed owning-domain port, no names/references/support data exported."""

from typing import Protocol
from uuid import UUID

from sqlalchemy import select

from neuroproctor.common.errors import ApiError
from neuroproctor.modules.authorization.policy import Action, Resource, require
from neuroproctor.modules.authorization.repository import AuthorizationTransaction
from neuroproctor.modules.directory.models import MemberRow, PersonKind, PersonRow, RosterRow


class DirectoryEligibility(Protocol):
    async def student(self, access: AuthorizationTransaction, student_id: UUID) -> None: ...
    async def person(
        self, access: AuthorizationTransaction, person_id: UUID, kind: str, exam_id: UUID
    ) -> None: ...
    async def roster(
        self, access: AuthorizationTransaction, roster_id: UUID, exam_id: UUID
    ) -> list[UUID]: ...


class SQLDirectoryEligibility:
    async def student(self, access: AuthorizationTransaction, student_id: UUID) -> None:
        # Self-only public port; staff oversight must not expose support metadata.
        if student_id != access.principal.id:
            raise ApiError("AUTHORIZATION_DENIED", "Access is not permitted", 403)
        row = await access.session.scalar(
            select(PersonRow).where(
                PersonRow.institution_id == access.principal.institution_id,
                PersonRow.id == student_id,
            )
        )
        if row is None or row.kind != "student" or row.status != "active":
            raise ApiError("STUDENT_NOT_ELIGIBLE", "Student is not eligible", 409)

    def authorize(self, access: AuthorizationTransaction, exam_id: UUID) -> UUID:
        tenant = access.principal.institution_id
        require(
            access.principal,
            access.assignments,
            Action.EXAM_MANAGE,
            Resource(institution_id=tenant, id=exam_id, exam_id=exam_id),
        )
        return tenant

    async def person(
        self, access: AuthorizationTransaction, person_id: UUID, kind: str, exam_id: UUID
    ) -> None:
        tenant = self.authorize(access, exam_id)
        row = await access.session.scalar(
            select(PersonRow).where(PersonRow.institution_id == tenant, PersonRow.id == person_id)
        )
        if row is None:
            raise ApiError("RESOURCE_NOT_FOUND", "Resource is not available", 404)
        if (
            kind not in {str(value) for value in PersonKind}
            or row.kind != kind
            or row.status != "active"
        ):
            raise ApiError("PERSON_NOT_ELIGIBLE", "Person is not eligible for this assignment", 409)

    async def roster(
        self, access: AuthorizationTransaction, roster_id: UUID, exam_id: UUID
    ) -> list[UUID]:
        tenant = self.authorize(access, exam_id)
        row = await access.session.scalar(
            select(RosterRow).where(RosterRow.institution_id == tenant, RosterRow.id == roster_id)
        )
        if row is None:
            raise ApiError("RESOURCE_NOT_FOUND", "Resource is not available", 404)
        if row.status != "active":
            raise ApiError("ROSTER_NOT_ELIGIBLE", "Roster is not eligible", 409)
        ids = list(
            await access.session.scalars(
                select(MemberRow.person_id)
                .where(MemberRow.institution_id == tenant, MemberRow.roster_id == roster_id)
                .order_by(MemberRow.person_id)
                .limit(101)
            )
        )
        if not 1 <= len(ids) <= 100:
            raise ApiError("ROSTER_NOT_ELIGIBLE", "Roster must contain one to 100 members", 409)
        return ids
