import os
import socket
import time
from sqlalchemy.ext.asyncio import AsyncEngine, create_async_engine
from sqlalchemy.orm import DeclarativeBase

from neuroproctor.common.config import get_settings


class Base(DeclarativeBase):
    """Shared persistence metadata; domain adapters own their individual tables."""


_pg_available_cache: tuple[bool, float] | None = None


def is_pg_available(timeout: float = 0.05) -> bool:
    """Fast socket probe to determine whether PostgreSQL is reachable.

    Caches the result for 5 seconds to eliminate connection latency in development mode
    when PostgreSQL is offline, while allowing automatic recovery when it comes online.
    """
    global _pg_available_cache
    now = time.time()
    if _pg_available_cache is not None:
        cached_val, cached_time = _pg_available_cache
        if now - cached_time < 5.0:
            return cached_val

    try:
        settings = get_settings()
        host = "127.0.0.1"
        port = 5432
        raw_url = (
            settings.authorization_database_url.get_secret_value()
            if settings.authorization_database_url is not None
            else os.environ.get("DATABASE_URL", "")
        )
        url = str(raw_url)
        if "@" in url:
            host_part = url.split("@", 1)[1].split("/", 1)[0]
            if ":" in host_part:
                h, p = host_part.split(":", 1)
                host = h
                try:
                    port = int(p)
                except ValueError:
                    port = 5432
            else:
                host = host_part

        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
            sock.settimeout(timeout)
            sock.connect((host, port))
            _pg_available_cache = (True, now)
            return True
    except Exception:
        _pg_available_cache = (False, now)
        return False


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
