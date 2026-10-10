"""Explicit synthetic-only local operator bootstrap. No public superadmin endpoint."""

from __future__ import annotations

import argparse
import asyncio
import sys
from uuid import UUID, uuid4

from sqlalchemy.ext.asyncio import create_async_engine

from local_database import database_url, local_environment
from neuroproctor.modules.authorization.bootstrap import bootstrap_synthetic


async def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--synthetic", action="store_true", required=True)
    parser.add_argument("--subject", required=True, type=UUID)
    parser.add_argument("--institution", type=UUID)
    args = parser.parse_args()
    values = local_environment()
    tenant = args.institution or uuid4()
    engine = create_async_engine(
        database_url(values, values["NEUROPROCTOR_POSTGRES_DB"]), hide_parameters=True
    )
    try:
        principal_id = await bootstrap_synthetic(
            engine, args.subject, tenant, environment=values["NEUROPROCTOR_ENVIRONMENT"]
        )
        print(
            f"Synthetic institution {tenant}; administrator principal {principal_id}; bootstrap audited"
        )
    finally:
        await engine.dispose()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except Exception as exc:
        print(
            f"Synthetic bootstrap refused/failed ({type(exc).__name__}); raw DB errors withheld",
            file=sys.stderr,
        )
        raise SystemExit(1) from None
