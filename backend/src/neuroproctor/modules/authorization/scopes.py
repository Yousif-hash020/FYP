from typing import Protocol
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession


class ScopeResolver(Protocol):
    async def available(
        self, session: AsyncSession, institution_id: UUID, scope_type: str, scope_id: UUID
    ) -> bool: ...
