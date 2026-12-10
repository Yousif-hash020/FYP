"""Stdlib-only guard probe; never imports HTTP/ASGI clients or reads credentials."""

import math
import os
import sqlite3
import time
from contextlib import closing
from pathlib import Path

MAX_HEARTBEAT_AGE = 4


def heartbeat_fresh(tick: object) -> bool:
    if not isinstance(tick, (int, float)):
        return False
    age = time.time() - tick
    return math.isfinite(age) and 0 <= age <= MAX_HEARTBEAT_AGE


def journal_healthy(path: Path) -> bool:
    try:
        if (
            not path.is_absolute()
            or path.suffix != ".sqlite"
            or path.is_symlink()
            or any(parent.is_symlink() for parent in path.parents)
        ):
            return False
        # Read-only, bounded lock wait, and guaranteed close even on schema faults.
        with closing(sqlite3.connect(path.as_uri() + "?mode=ro", timeout=0.25, uri=True)) as db:
            row = db.execute("SELECT tick FROM health WHERE id=1").fetchone()
        return row is not None and heartbeat_fresh(row[0])
    except (sqlite3.Error, OSError, ValueError, TypeError):
        return False


def main() -> int:
    os.umask(0o077)
    return 0 if journal_healthy(Path(os.environ.get("NEUROPROCTOR_MEDIA_GUARD_PATH", ""))) else 1


if __name__ == "__main__":
    raise SystemExit(main())
