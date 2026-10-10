from sqlalchemy.ext.asyncio import AsyncEngine, create_async_engine
from sqlalchemy.orm import DeclarativeBase


class Base(DeclarativeBase):
    """Shared persistence metadata; domain adapters own their individual tables."""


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
