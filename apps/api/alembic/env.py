"""Async migrations. Credentials are injected by the local operator, never logged."""

import asyncio
import os

from sqlalchemy import Connection
from sqlalchemy.ext.asyncio import create_async_engine

from alembic import context
from neuroproctor.modules.authorization.models import Base


def configure(connection: Connection) -> None:
    context.configure(connection=connection, target_metadata=Base.metadata)
    with context.begin_transaction():
        context.run_migrations()


async def migrate() -> None:
    url = os.environ.get("NEUROPROCTOR_MIGRATION_DATABASE_URL")
    if not url:
        raise RuntimeError("Explicit migration credentials are required")
    if os.environ.get("NEUROPROCTOR_ENVIRONMENT", "development") not in {"development", "test"}:
        raise RuntimeError("This local migration entrypoint refuses deployed environments")
    engine = create_async_engine(url, hide_parameters=True)
    try:
        async with engine.connect() as connection:
            await connection.run_sync(configure)
    finally:
        await engine.dispose()


if context.is_offline_mode():
    raise RuntimeError("Offline migration is not supported by this security rehearsal")
asyncio.run(migrate())
