import asyncio
import sqlite3
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from pathlib import Path
from uuid import UUID, uuid4

import pytest

from neuroproctor.common.errors import ApiError
from neuroproctor.modules.media.control import LiveKitControl
from neuroproctor.modules.media.guard import MediaGuard, MediaLeaseStore


def store(tmp_path: Path) -> MediaLeaseStore:
    result = MediaLeaseStore(tmp_path / "cleanup.sqlite")
    result.initialize()
    result.tick()
    return result


def test_journal_path_is_operator_absolute_sqlite(tmp_path: Path) -> None:
    for path in (Path("relative.sqlite"), tmp_path / "not-a-database.txt"):
        with pytest.raises(ValueError):
            MediaLeaseStore(path)


def test_pre_yield_sqlite_failure_closes_handle(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    class InitializationFault:
        """Unit-only SQLite initialization fault, not actual SFU evidence."""

        closed = False

        def execute(self, statement: str) -> None:
            assert statement == "PRAGMA synchronous=FULL"
            raise sqlite3.OperationalError("synthetic journal contention")

        def close(self) -> None:
            self.closed = True

    fault = InitializationFault()
    monkeypatch.setattr(sqlite3, "connect", lambda *args, **kwargs: fault)
    journal = MediaLeaseStore(tmp_path / "cleanup.sqlite")
    with pytest.raises(ApiError) as err:
        journal.ready()
    assert err.value.code == "MEDIA_GUARD_UNAVAILABLE"
    assert fault.closed


def test_missing_stale_or_future_guard_denies_admission(tmp_path: Path) -> None:
    missing = MediaLeaseStore(tmp_path / "missing.sqlite")
    with pytest.raises(ApiError):
        missing.ready()
    assert not missing.path.exists()
    journal = store(tmp_path)
    journal.ready()
    for tick in (time.time() - 5, time.time() + 5):
        with sqlite3.connect(journal.path) as db:
            db.execute("UPDATE health SET tick=? WHERE id=1", (tick,))
        with pytest.raises(ApiError):
            journal.ready()
        with pytest.raises(ApiError):
            journal.admit(uuid4(), uuid4(), datetime.now(UTC) + timedelta(seconds=30))
    assert journal.pending() == []


def test_duplicate_atomic_admission_durable_terminal_replay_denial(tmp_path: Path) -> None:
    journal = store(tmp_path)
    grant, room = uuid4(), uuid4()
    expires = datetime.now(UTC) + timedelta(seconds=30)

    def admit(_: int) -> bool:
        try:
            journal.admit(grant, room, expires)
            return True
        except ApiError:
            return False

    with ThreadPoolExecutor(max_workers=4) as pool:
        assert sum(pool.map(admit, range(16))) == 1
    reopened = MediaLeaseStore(journal.path)
    assert len(reopened.pending()) == 1
    assert reopened.pending()[0].room_id == room
    reopened.request(grant)
    assert reopened.pending()[0].requested
    reopened.acknowledged(grant)
    assert reopened.pending() == []
    with pytest.raises(ApiError) as err:
        reopened.admit(grant, room, expires)
    assert err.value.code == "MEDIA_GRANT_USED"


def test_global_pending_cap_and_deadline_bounds(tmp_path: Path) -> None:
    journal = store(tmp_path)
    for delay in (-1, 61):
        with pytest.raises(ApiError):
            journal.admit(uuid4(), uuid4(), datetime.now(UTC) + timedelta(seconds=delay))
    for _ in range(64):
        journal.admit(uuid4(), uuid4(), datetime.now(UTC) + timedelta(seconds=30))
    with pytest.raises(ApiError) as err:
        journal.admit(uuid4(), uuid4(), datetime.now(UTC) + timedelta(seconds=30))
    assert err.value.code == "MEDIA_CONNECTION_LIMIT"
    assert len(journal.pending()) == 64


class FaultControl(LiveKitControl):
    """Explicit guard-unit fault injector, not evidence of actual SFU enforcement."""

    def __init__(self) -> None:
        self.failed = False
        self.removals: list[tuple[UUID, UUID]] = []

    async def remove(self, room_id: UUID, participant_id: UUID) -> None:
        if self.failed:
            raise ApiError("MEDIA_CONTROL_UNAVAILABLE", "Synthetic control outage", 503)
        self.removals.append((room_id, participant_id))

    async def healthy(self) -> None:
        if self.failed:
            raise ApiError("MEDIA_CONTROL_UNAVAILABLE", "Synthetic control outage", 503)


def test_restart_invalidates_prior_readiness_before_durable_reconciliation(tmp_path: Path) -> None:
    async def scenario() -> None:
        journal = store(tmp_path)
        grant, room = uuid4(), uuid4()
        journal.admit(grant, room, datetime.now(UTC) + timedelta(seconds=30))
        restarted = MediaLeaseStore(journal.path)
        restarted.initialize()
        assert len(restarted.pending()) == 1
        with pytest.raises(ApiError):
            restarted.ready()
        with pytest.raises(ApiError):
            restarted.admit(uuid4(), uuid4(), datetime.now(UTC) + timedelta(seconds=30))
        control = FaultControl()
        assert await MediaGuard(restarted, control).step()
        assert control.removals == [(room, grant)] and restarted.pending() == []
        restarted.ready()

    asyncio.run(scenario())


def test_restart_reconciliation_and_durable_control_retry(tmp_path: Path) -> None:
    async def scenario() -> None:
        journal = store(tmp_path)
        grant, room = uuid4(), uuid4()
        journal.admit(grant, room, datetime.now(UTC) + timedelta(seconds=30))
        control = FaultControl()
        guard = MediaGuard(journal, control)
        control.failed = True
        assert not await guard.step()
        assert len(journal.pending()) == 1
        control.failed = False
        assert await guard.step()
        assert control.removals == [(room, grant)]
        assert journal.pending() == []
        journal.ready()
        second = uuid4()
        journal.admit(second, room, datetime.now(UTC) + timedelta(seconds=30))
        assert await guard.step()
        assert len(control.removals) == 1  # Healthy, unexpired connection remains.
        journal.request(second)
        control.failed = True
        assert not await guard.step()
        assert journal.pending()[0].requested
        control.failed = False
        assert await guard.step()
        assert control.removals[-1] == (room, second)
        assert journal.pending() == []

    asyncio.run(scenario())
