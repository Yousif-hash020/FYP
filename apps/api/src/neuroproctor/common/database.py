import os
from sqlalchemy.ext.asyncio import AsyncEngine, create_async_engine
from sqlalchemy.orm import DeclarativeBase

from neuroproctor.common.config import get_settings


class Base(DeclarativeBase):
    """Shared persistence metadata; domain adapters own their individual tables."""


def is_production_mode() -> bool:
    """Determine whether the active environment requires strict production database enforcement.

    In production or staging, silent fallback to SQLite is strictly forbidden.
    Any database connection failure or write failure must raise an error rather than
    silently redirecting writes or reads to the SQLite development database.
    """
    env = os.environ.get("NEUROPROCTOR_ENVIRONMENT", os.environ.get("APP_ENV", ""))
    if env:
        return env.strip().lower() in ("production", "staging")
    try:
        settings = get_settings()
        return settings.environment in ("production", "staging")
    except Exception:
        return False


def create_database(url: str) -> AsyncEngine:
    """Bounded PostgreSQL connections; never expose credentials in engine logs/errors."""
    return create_async_engine(
        url,
        pool_size=5,
        max_overflow=0,
        pool_timeout=3,
        pool_pre_ping=True,
        hide_parameters=True,
        connect_args={"timeout": 3, "command_timeout": 5},
    )
