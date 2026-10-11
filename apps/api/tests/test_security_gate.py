"""A successful scanner process must not hide skipped files or an empty scan."""

import importlib.util
import json
from pathlib import Path
from types import ModuleType

import pytest


def task_module() -> ModuleType:
    path = Path(__file__).resolve().parents[3] / "scripts" / "tasks.py"
    spec = importlib.util.spec_from_file_location("recovery_security_tasks", path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.mark.parametrize(
    "report",
    [
        {"errors": [{"filename": "source.py", "reason": "exception while scanning file"}]},
        {"metrics": {"_totals": {"loc": 10}}},
        {"errors": [], "metrics": {"_totals": {"loc": 0}}},
    ],
)
def test_zero_exit_scan_with_missing_coverage_is_rejected(
    tmp_path: Path, report: dict[str, object]
) -> None:
    tasks = task_module()
    path = tmp_path / "bandit.json"
    path.write_text(json.dumps(report), encoding="utf-8")
    with pytest.raises(tasks.TaskFailure):
        tasks.verify_bandit_report(path)


def test_complete_successful_scan_is_accepted(tmp_path: Path) -> None:
    tasks = task_module()
    path = tmp_path / "bandit.json"
    path.write_text(
        json.dumps({"errors": [], "results": [], "metrics": {"_totals": {"loc": 10}}}),
        encoding="utf-8",
    )
    tasks.verify_bandit_report(path)
