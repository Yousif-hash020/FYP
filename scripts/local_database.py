"""Local-only database operations. Never log a DSN or generated credential."""

from __future__ import annotations

import os
import subprocess
from pathlib import Path

from sqlalchemy import URL

ROOT = Path(__file__).resolve().parents[1]


def local_environment() -> dict[str, str]:
    values = {}
    for line in (ROOT / ".env").read_text(encoding="utf-8").splitlines():
        if line and not line.startswith("#") and "=" in line:
            key, value = line.split("=", 1)
            values[key] = value
    if values.get("NEUROPROCTOR_ENVIRONMENT") not in {"development", "test"}:
        raise RuntimeError("Local database tooling refuses deployed environments")
    return values


def database_url(
    values: dict[str, str], database: str, *, runtime: bool = False
) -> str:
    return URL.create(
        "postgresql+asyncpg",
        username="neuroproctor_app"
        if runtime
        else values["NEUROPROCTOR_POSTGRES_USER"],
        password=values[
            "NEUROPROCTOR_APP_DB_PASSWORD"
            if runtime
            else "NEUROPROCTOR_POSTGRES_PASSWORD"
        ],
        host="127.0.0.1",
        port=5432,
        database=database,
    ).render_as_string(hide_password=False)


def alembic(url: str, *args: str) -> None:
    env = {
        **os.environ,
        "NEUROPROCTOR_MIGRATION_DATABASE_URL": url,
        "NEUROPROCTOR_ENVIRONMENT": "test",
    }
    result = subprocess.run(
        ["uv", "run", "alembic", *args],
        cwd=ROOT / "apps" / "api",
        env=env,
        capture_output=True,
        text=True,
    )
    if result.returncode:
        # asyncpg exceptions may include connection information. Raw stderr is
        # deliberately not emitted here; no secret can enter task logs.
        raise RuntimeError(
            f"Alembic {args[0]} failed; inspect the local DB health and migration code"
        )
    print(f"Alembic {' '.join(args)} succeeded")
