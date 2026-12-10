"""Ports and protocols for telemetry and subsystem health verification."""

from __future__ import annotations

from typing import Protocol

from neuroproctor.modules.telemetry.models import SubsystemHealth


class SubsystemProbePort(Protocol):
    """Port for probing the health of an external subsystem (Database, Cache, SFU, Storage)."""

    async def probe(self) -> SubsystemHealth: ...


class DatabaseHealthPort(Protocol):
    """Port for testing primary database liveness and latency."""

    async def ping_database(self) -> tuple[bool, float, str | None]: ...


class CacheHealthPort(Protocol):
    """Port for testing Redis/cache liveness and latency."""

    async def ping_cache(self) -> tuple[bool, float, str | None]: ...


class StorageHealthPort(Protocol):
    """Port for testing object storage/evidence directory health."""

    async def ping_storage(self) -> tuple[bool, float, str | None]: ...
