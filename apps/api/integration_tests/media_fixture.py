"""Strict cleanup of newly created synthetic guard fixtures, never runtime journals."""

import asyncio
import tempfile
import time
from pathlib import Path


async def cleanup_private_fixture(temporary: tempfile.TemporaryDirectory[str]) -> None:
    target = Path(temporary.name)
    resolved = target.resolve()
    if (
        target.is_symlink()
        or resolved.parent != Path(tempfile.gettempdir()).resolve()
        or not resolved.name.startswith("np-media-guard-")
    ):
        raise ValueError("Refusing cleanup outside the generated private media fixture")
    # Process.wait() confirms exit, but Windows may briefly retain a terminated
    # child's SHM mapping. Retry only sharing/permission failures, with a hard
    # five-second retry budget. No ignore_errors, chmod, or runtime-volume removal.
    deadline = time.monotonic() + 5
    for attempt in range(50):
        try:
            temporary.cleanup()
            if resolved.exists():
                raise RuntimeError("Private media fixture cleanup did not remove its directory")
            return
        except PermissionError:
            remaining = deadline - time.monotonic()
            if attempt == 49 or remaining <= 0:
                raise
            await asyncio.sleep(min(0.1, remaining))
