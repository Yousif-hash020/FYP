import ast
import inspect
import math
import sqlite3
import time
from contextlib import closing
from pathlib import Path

import pytest

from neuroproctor.modules.media import health
from neuroproctor.modules.media.health import heartbeat_fresh, journal_healthy


@pytest.mark.parametrize("age", [-5.0, 4.1, math.inf, -math.inf, math.nan])
def test_stale_future_nonfinite_heartbeat_denied(age: float) -> None:
    assert not heartbeat_fresh(time.time() - age)


@pytest.mark.parametrize("tick", [None, "invalid", "1791726237.5"])
def test_non_numeric_heartbeat_denied(tick: object) -> None:
    assert not heartbeat_fresh(tick)


def test_probe_reads_fresh_heartbeat_without_creating_missing_file(tmp_path: Path) -> None:
    path = tmp_path / "cleanup.sqlite"
    assert not journal_healthy(path) and not path.exists()
    with closing(sqlite3.connect(path)) as db, db:
        db.execute("CREATE TABLE health(id INTEGER PRIMARY KEY, tick REAL)")
        db.execute("INSERT INTO health VALUES(1,?)", (time.time(),))
    assert journal_healthy(path)
    for tick in (time.time() - 5, time.time() + 5, None, "invalid"):
        with closing(sqlite3.connect(path)) as db, db:
            db.execute("UPDATE health SET tick=? WHERE id=1", (tick,))
        assert not journal_healthy(path)


def test_relative_wrong_suffix_or_wrong_schema_denied(tmp_path: Path) -> None:
    assert not journal_healthy(Path("relative.sqlite"))
    assert not journal_healthy(tmp_path / "wrong.txt")
    path = tmp_path / "cleanup.sqlite"
    with closing(sqlite3.connect(path)):
        pass
    assert not journal_healthy(path)


def test_probe_entrypoint_fails_closed_without_path(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setenv("NEUROPROCTOR_MEDIA_GUARD_PATH", str(tmp_path / "missing.sqlite"))
    assert health.main() == 1
    assert not capsys.readouterr().out


def test_probe_source_imports_only_stdlib() -> None:
    tree = ast.parse(inspect.getsource(health))
    imports: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            imports.update(alias.name.split(".")[0] for alias in node.names)
        if isinstance(node, ast.ImportFrom):
            assert node.level == 0 and node.module is not None
            imports.add(node.module.split(".")[0])
    assert imports <= {"math", "os", "sqlite3", "time", "contextlib", "pathlib"}
