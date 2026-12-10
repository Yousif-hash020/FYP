"""Operator-only synthetic bootstrap, deliberately unavailable through HTTP."""

from uuid import UUID, uuid4

from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncEngine, async_sessionmaker

from neuroproctor.modules.authorization.models import (
    AssignmentRow,
    AuditRow,
    PrincipalRow,
    TenantRow,
    identity_key,
)


async def bootstrap_synthetic(
    engine: AsyncEngine,
    subject: UUID,
    tenant: UUID,
    *,
    environment: str,
) -> UUID:
    if environment not in {"development", "test"}:
        raise RuntimeError("Synthetic bootstrap refuses deployed environments")
    issuer = "http://localhost:8081/realms/neuroproctor"
    factory = async_sessionmaker(engine, expire_on_commit=False)
    async with factory() as db, db.begin():
        await db.execute(text("SELECT pg_advisory_xact_lock(7303001)"))
        if await db.scalar(select(TenantRow).where(TenantRow.id == tenant)) is not None:
            raise RuntimeError("Bootstrap refuses an existing institution")
        fingerprint = identity_key(issuer, str(subject))
        if await db.scalar(select(PrincipalRow.id).where(PrincipalRow.identity_key == fingerprint)):
            raise RuntimeError("Subject is already provisioned")
        db.add(TenantRow(id=tenant))
        await db.flush()
        principal = PrincipalRow(institution_id=tenant, identity_key=fingerprint)
        db.add(principal)
        await db.flush()
        db.add(
            AssignmentRow(
                institution_id=tenant,
                principal_id=principal.id,
                role="university_admin",
                scope_type="institution",
                scope_id=tenant,
            )
        )
        db.add(
            AuditRow(
                institution_id=tenant,
                actor_id=None,
                action="operator.synthetic_bootstrap",
                object_id=principal.id,
                request_id=uuid4(),
            )
        )
        return principal.id
