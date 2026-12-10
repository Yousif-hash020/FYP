"""Owning-domain access port for Attempts; exports no participant/profile records."""

from typing import Protocol
from uuid import UUID

from sqlalchemy import select

from neuroproctor.common.errors import ApiError
from neuroproctor.modules.authorization.models import Role
from neuroproctor.modules.authorization.policy import Action, Resource, permits, require
from neuroproctor.modules.authorization.repository import AuthorizationTransaction
from neuroproctor.modules.exams.models import (
    EnrollmentRow,
    Exam,
    ExamRow,
    InvigilatorRow,
    PolicyRow,
    stored_monitoring_policy,
)


class AttemptExamAccess(Protocol):
    async def invigilator(self, access: AuthorizationTransaction, exam_id: UUID) -> None: ...

    async def exam(
        self,
        access: AuthorizationTransaction,
        exam_id: UUID,
        owner_id: UUID,
        *,
        staff: bool,
        attempt_id: UUID | None = None,
    ) -> Exam: ...
    async def eligible(
        self, access: AuthorizationTransaction, offset: int, limit: int
    ) -> list[Exam]: ...


class SQLAttemptExamAccess:
    async def invigilator(self, access: AuthorizationTransaction, exam_id: UUID) -> None:
        # A metadata administrator does not automatically obtain live-view access.
        require(
            access.principal,
            access.assignments,
            Action.MEDIA_VIEW,
            Resource(institution_id=access.principal.institution_id, id=exam_id, exam_id=exam_id),
        )
        assigned = await access.session.scalar(
            select(InvigilatorRow.principal_id).where(
                InvigilatorRow.institution_id == access.principal.institution_id,
                InvigilatorRow.exam_id == exam_id,
                InvigilatorRow.principal_id == access.principal.id,
            )
        )
        if assigned is None:
            raise ApiError("AUTHORIZATION_DENIED", "Access is not permitted", 403)

    async def exam(
        self,
        access: AuthorizationTransaction,
        exam_id: UUID,
        owner_id: UUID,
        *,
        staff: bool,
        attempt_id: UUID | None = None,
    ) -> Exam:
        tenant = access.principal.institution_id
        resource = Resource(
            institution_id=tenant,
            id=exam_id,
            exam_id=exam_id,
            owner_id=owner_id,
            attempt_id=attempt_id,
        )
        require(
            access.principal,
            access.assignments,
            Action.EXAM_READ if staff else Action.ATTEMPT_PARTICIPATE,
            resource,
        )
        row = await access.session.scalar(
            select(ExamRow).where(ExamRow.institution_id == tenant, ExamRow.id == exam_id)
        )
        if row is None:
            raise ApiError("RESOURCE_NOT_FOUND", "Resource is not available", 404)
        if staff:
            if not permits(access.principal, access.assignments, Action.EXAM_MANAGE, resource):
                assigned = await access.session.scalar(
                    select(InvigilatorRow.principal_id).where(
                        InvigilatorRow.institution_id == tenant,
                        InvigilatorRow.exam_id == exam_id,
                        InvigilatorRow.principal_id == access.principal.id,
                    )
                )
                if assigned is None:
                    raise ApiError("AUTHORIZATION_DENIED", "Access is not permitted", 403)
        else:
            enrolled = await access.session.scalar(
                select(EnrollmentRow.principal_id).where(
                    EnrollmentRow.institution_id == tenant,
                    EnrollmentRow.exam_id == exam_id,
                    EnrollmentRow.principal_id == owner_id,
                )
            )
            if enrolled is None:
                raise ApiError("AUTHORIZATION_DENIED", "Access is not permitted", 403)
        policy = await access.session.scalar(
            select(PolicyRow).where(
                PolicyRow.institution_id == tenant,
                PolicyRow.exam_id == exam_id,
                PolicyRow.version == row.policy_version,
            )
        )
        if policy is None:
            raise ApiError("EXAM_UNAVAILABLE", "Exam policy is unavailable", 503)
        return Exam(
            id=row.id,
            institution_id=tenant,
            title=row.title,
            course=row.course,
            start_at=row.start_at,
            end_at=row.end_at,
            status=row.status,
            revision=row.revision,
            policy_version=row.policy_version,
            policy=stored_monitoring_policy(policy.policy),
        )

    async def eligible(
        self, access: AuthorizationTransaction, offset: int, limit: int
    ) -> list[Exam]:
        tenant, owner = access.principal.institution_id, access.principal.id
        if not any(a.role == Role.STUDENT for a in access.assignments):
            raise ApiError("AUTHORIZATION_DENIED", "Access is not permitted", 403)
        ids = await access.session.scalars(
            select(ExamRow.id)
            .join(
                EnrollmentRow,
                (EnrollmentRow.exam_id == ExamRow.id)
                & (EnrollmentRow.institution_id == ExamRow.institution_id),
            )
            .where(
                ExamRow.institution_id == tenant,
                EnrollmentRow.principal_id == owner,
                ExamRow.status == "published",
            )
            .order_by(ExamRow.start_at, ExamRow.id)
            .offset(offset)
            .limit(limit)
        )
        result = []
        for eid in ids:
            resource = Resource(institution_id=tenant, id=eid, exam_id=eid, owner_id=owner)
            if permits(access.principal, access.assignments, Action.ATTEMPT_PARTICIPATE, resource):
                result.append(await self.exam(access, eid, owner, staff=False))
        return result
