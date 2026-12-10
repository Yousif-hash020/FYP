"""Enrollment authorization composes owning directory and authorization ports."""

from typing import Protocol
from uuid import UUID

from neuroproctor.modules.authorization.policy import Action, Resource, require
from neuroproctor.modules.authorization.repository import AuthorizationTransaction
from neuroproctor.modules.directory.eligibility import DirectoryEligibility


class EnrollmentAccess(Protocol):
    async def student(self, tx: AuthorizationTransaction) -> UUID: ...


class SQLEnrollmentAccess:
    def __init__(self, directory: DirectoryEligibility):
        self.directory = directory

    async def student(self, tx: AuthorizationTransaction) -> UUID:
        require(
            tx.principal,
            tx.assignments,
            Action.ENROLLMENT_SELF,
            Resource(
                institution_id=tx.principal.institution_id,
                id=tx.principal.id,
                owner_id=tx.principal.id,
            ),
        )
        await self.directory.student(tx, tx.principal.id)
        return tx.principal.id


def require_manager(tx: AuthorizationTransaction) -> None:
    require(
        tx.principal,
        tx.assignments,
        Action.ENROLLMENT_MANAGE,
        Resource(
            institution_id=tx.principal.institution_id,
            id=tx.principal.institution_id,
        ),
    )
