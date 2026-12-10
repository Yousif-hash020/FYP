"""Independent durable media-removal guard; no media or credentials in its journal."""

from __future__ import annotations

import asyncio
import os
import sqlite3
import time
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from uuid import UUID

from neuroproctor.common.errors import ApiError
from neuroproctor.modules.media.control import LiveKitControl
from neuroproctor.modules.media.health import heartbeat_fresh


@dataclass(frozen=True)
class Removal:
    grant_id: UUID
    room_id: UUID
    expires_at: float
    requested: bool


class MediaLeaseStore:
    """Fixed operator path. SQLite locking/synchronous FULL covers admission and retry."""

    def __init__(self, path: Path):
        if not path.is_absolute() or path.suffix != ".sqlite" or path.is_symlink():
            raise ValueError("Media guard requires an absolute private SQLite journal path")
        self.path = path

    @contextmanager
    def connection(self, *, create: bool = False) -> Iterator[sqlite3.Connection]:
        try:
            connection = sqlite3.connect(
                self.path.as_uri() + ("?mode=rwc" if create else "?mode=rw"),
                timeout=0.25,
                uri=True,
            )
            try:
                # Initialization may fail under a concurrent WAL writer. Close
                # even before yielding; SQLite's transaction context alone does
                # not close the handle (including Windows WAL/SHM mappings).
                connection.execute("PRAGMA synchronous=FULL")
                yield connection
            finally:
                connection.close()
        except sqlite3.Error:
            raise ApiError("MEDIA_GUARD_UNAVAILABLE", "Media cleanup is unavailable", 503) from None

    def initialize(self) -> None:
        # Only the operator/guard initializes this private directory, never a route.
        self.path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        if any(parent.is_symlink() for parent in self.path.parents):
            raise ValueError("Media journal must not follow symlink directories")
        with self.connection(create=True) as db, db:
            db.execute("PRAGMA journal_mode=WAL")
            db.execute(
                "CREATE TABLE IF NOT EXISTS connections ("
                "grant_id TEXT PRIMARY KEY, room_id TEXT NOT NULL, expires_at REAL NOT NULL, "
                "requested INTEGER NOT NULL DEFAULT 0 CHECK(requested IN (0,1)), "
                "removed_at REAL)"
            )
            db.execute("CREATE TABLE IF NOT EXISTS health (id INTEGER PRIMARY KEY, tick REAL)")
            db.execute("INSERT OR IGNORE INTO health VALUES(1, 0)")
            # A restarted guard must not advertise its predecessor's still-fresh
            # heartbeat while durable pending removals are being reconciled.
            db.execute("UPDATE health SET tick=0 WHERE id=1")
        if os.name != "nt":
            self.path.chmod(0o600)

    def ready(self) -> None:
        with self.connection() as db:
            row = db.execute("SELECT tick FROM health WHERE id=1").fetchone()
        if row is None or not heartbeat_fresh(row[0]):
            raise ApiError("MEDIA_GUARD_UNAVAILABLE", "Media cleanup is unavailable", 503)

    def tick(self) -> None:
        with self.connection() as db, db:
            db.execute("UPDATE health SET tick=? WHERE id=1", (time.time(),))

    def admit(self, grant_id: UUID, room_id: UUID, expires_at: datetime) -> None:
        expires = expires_at.timestamp()
        if not 0 < expires - time.time() <= 60:
            raise ApiError("MEDIA_GRANT_EXPIRED", "Media grant is no longer active", 403)
        with self.connection() as db:
            db.execute("BEGIN IMMEDIATE")
            try:
                row = db.execute("SELECT tick FROM health WHERE id=1").fetchone()
                if row is None or not heartbeat_fresh(row[0]):
                    raise ApiError("MEDIA_GUARD_UNAVAILABLE", "Media cleanup is unavailable", 503)
                pending, total = db.execute(
                    "SELECT count(*) FILTER(WHERE removed_at IS NULL), count(*) FROM connections"
                ).fetchone()
                if pending >= 64 or total >= 20000:
                    raise ApiError("MEDIA_CONNECTION_LIMIT", "Media cleanup is at capacity", 409)
                if db.execute(
                    "SELECT 1 FROM connections WHERE grant_id=?", (str(grant_id),)
                ).fetchone():
                    raise ApiError("MEDIA_GRANT_USED", "A fresh media grant is required", 409)
                db.execute(
                    "INSERT INTO connections(grant_id, room_id, expires_at) VALUES(?,?,?)",
                    (str(grant_id), str(room_id), expires),
                )
                db.commit()
            finally:
                if db.in_transaction:
                    db.rollback()

    def request(self, grant_id: UUID) -> None:
        with self.connection() as db, db:
            db.execute(
                "UPDATE connections SET requested=1 WHERE grant_id=? AND removed_at IS NULL",
                (str(grant_id),),
            )

    def require_active(self, grant_id: UUID, room_id: UUID) -> None:
        """Private dependent-worker check; expiry/removal never grants authority."""
        self.ready()
        with self.connection() as db:
            row = db.execute(
                "SELECT room_id, expires_at, requested, removed_at FROM connections "
                "WHERE grant_id=?",
                (str(grant_id),),
            ).fetchone()
        if (
            row is None
            or row[0] != str(room_id)
            or row[1] <= time.time()
            or row[2]
            or row[3] is not None
        ):
            raise ApiError("MEDIA_CONNECTION_ENDED", "Media connection authority has ended", 403)

    def pending(self) -> list[Removal]:
        with self.connection() as db:
            rows = db.execute(
                "SELECT grant_id, room_id, expires_at, requested FROM connections "
                "WHERE removed_at IS NULL ORDER BY expires_at LIMIT 64"
            ).fetchall()
        return [Removal(UUID(g), UUID(r), float(e), bool(q)) for g, r, e, q in rows]

    def acknowledged(self, grant_id: UUID) -> None:
        with self.connection() as db, db:
            db.execute(
                "UPDATE connections SET requested=1, removed_at=? "
                "WHERE grant_id=? AND removed_at IS NULL",
                (time.time(), str(grant_id)),
            )


class MediaGuard:
    def __init__(self, store: MediaLeaseStore, control: LiveKitControl):
        self.store, self.control = store, control
        self._known: dict[UUID, Removal] = {}
        self._reconciling = True

    async def step(self) -> bool:
        healthy = True
        try:
            rows = await asyncio.to_thread(self.store.pending)
            self._known = {entry.grant_id: entry for entry in rows}
        except ApiError:
            # Retain bounded known deadlines when the journal is unavailable.
            healthy = False
        semaphore = asyncio.Semaphore(4)

        async def remove(entry: Removal) -> bool:
            if not (self._reconciling or entry.requested or entry.expires_at <= time.time()):
                return True
            async with semaphore:
                try:
                    await self.control.remove(entry.room_id, entry.grant_id)
                    await asyncio.to_thread(self.store.acknowledged, entry.grant_id)
                    self._known.pop(entry.grant_id, None)
                    return True
                except ApiError:
                    return False

        try:
            async with asyncio.timeout(5):
                results = await asyncio.gather(
                    *(remove(entry) for entry in tuple(self._known.values()))
                )
                healthy = healthy and all(results)
        except TimeoutError:
            # Canceled calls are retry-safe; only completed removals get acknowledged.
            healthy = False
        if healthy:
            try:
                await self.control.healthy()
                await asyncio.to_thread(self.store.tick)
                self._reconciling = False
            except ApiError:
                healthy = False
        return healthy

    async def run(self) -> None:
        while True:
            await self.step()
            await asyncio.sleep(1)


async def main() -> None:
    from neuroproctor.common.config import Settings
    from neuroproctor.modules.media.tokens import LiveKitSigner

    settings = Settings()
    if (
        not settings.media_enabled
        or not settings.media_guard_path
        or not settings.livekit_url
        or not settings.livekit_api_key
        or settings.livekit_api_secret is None
    ):
        raise ValueError("Media guard requires explicit operator configuration")
    store = MediaLeaseStore(Path(settings.media_guard_path))
    await asyncio.to_thread(store.initialize)
    control = LiveKitControl(
        settings.livekit_url, LiveKitSigner(settings.livekit_api_key, settings.livekit_api_secret)
    )
    try:
        await MediaGuard(store, control).run()
    finally:
        await control.close()


if __name__ == "__main__":
    # POSIX file permissions for journal/WAL; Windows development additionally
    # requires the operator's private NTFS directory, never a shared/public path.
    os.umask(0o077)
    try:
        asyncio.run(main())
    except (ApiError, ValueError, OSError):
        raise SystemExit(
            "Media guard stopped; operator configuration/storage unavailable"
        ) from None
