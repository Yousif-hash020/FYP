"""Unit-only Windows sharing faults; actual SFU fixtures remain separately required."""

import asyncio
import tempfile
from pathlib import Path

import pytest

from integration_tests.media_fixture import cleanup_private_fixture


def test_transient_sharing_failure_retries_then_requires_directory_removed(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    temporary = tempfile.TemporaryDirectory(prefix="np-media-guard-")
    original = temporary.cleanup
    calls = 0

    def cleanup() -> None:
        nonlocal calls
        calls += 1
        if calls < 3:
            raise PermissionError("Synthetic Windows sharing fault")
        original()

    monkeypatch.setattr(temporary, "cleanup", cleanup)
    asyncio.run(cleanup_private_fixture(temporary))
    assert calls == 3 and not Path(temporary.name).exists()


def test_permanent_sharing_failure_is_not_suppressed(monkeypatch: pytest.MonkeyPatch) -> None:
    temporary = tempfile.TemporaryDirectory(prefix="np-media-guard-")
    original = temporary.cleanup
    calls = 0

    def cleanup() -> None:
        nonlocal calls
        calls += 1
        raise PermissionError("Synthetic permanent sharing fault")

    async def sleep(delay: float) -> None:
        assert delay == 0.1

    monkeypatch.setattr(temporary, "cleanup", cleanup)
    monkeypatch.setattr(asyncio, "sleep", sleep)
    try:
        with pytest.raises(PermissionError):
            asyncio.run(cleanup_private_fixture(temporary))
        assert calls == 50 and Path(temporary.name).exists()
    finally:
        original()


def test_cleanup_rejects_non_fixture_target(monkeypatch: pytest.MonkeyPatch) -> None:
    temporary = tempfile.TemporaryDirectory(prefix="np-media-guard-")
    original_name = temporary.name
    monkeypatch.setattr(temporary, "name", tempfile.gettempdir())
    try:
        with pytest.raises(ValueError, match="outside the generated private media fixture"):
            asyncio.run(cleanup_private_fixture(temporary))
        assert Path(original_name).exists()
    finally:
        monkeypatch.setattr(temporary, "name", original_name)
        temporary.cleanup()
