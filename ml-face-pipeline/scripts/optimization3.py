"""Append-only helpers for targeted pass03."""

import json
from hashlib import sha256

from bootstrap import ROOT

OUT = ROOT / "reports/optimization-pass-03"
LOCAL = ROOT / ".local/optimization-pass-03"
V2 = ROOT / ".local/independent-v2"


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def sha(path):
    return sha256(path.read_bytes()).hexdigest()


def save(name, data):
    path = OUT / name
    if path.exists():
        raise ValueError("Preserve pass03 evidence: " + name)
    path.write_text(json.dumps(data, indent=2, allow_nan=False) + "\n", encoding="utf-8")


def checkpoint(experiment, next_action):
    path = ROOT / "reports/optimization_progress.json"
    value = read(path)
    value.setdefault("experiments_pass03", []).append(experiment)
    value["next_action"] = next_action
    path.write_text(json.dumps(value, indent=2) + "\n", encoding="utf-8")
    (ROOT / "reports/NEXT_ACTION.md").write_text(next_action + "\n", encoding="utf-8")


def initialize():
    OUT.mkdir(exist_ok=True)
    LOCAL.mkdir(exist_ok=True)
    files = {}
    for folder in [
        "independent-v1",
        "independent-v2",
        "optimization-pass-01",
        "optimization-pass-02",
    ]:
        files.update(
            {
                p.relative_to(ROOT).as_posix(): sha(p)
                for p in (ROOT / "reports" / folder).rglob("*")
                if p.is_file()
            }
        )
    save("baseline.json", {"protected_files": files, "tests": 125, "version": "0.3.0"})
    save("progress-before-pass.json", read(ROOT / "reports/optimization_progress.json"))
    for source, destination in [
        ("reports/NEXT_ACTION.md", "next-before-pass.md"),
        ("handover/CODEX_FACE_PIPELINE_HANDOFF.md", "handoff-before-pass.md"),
        ("model_cards/artifacts.json", "artifacts-before-pass.json"),
    ]:
        (OUT / destination).write_bytes((ROOT / source).read_bytes())
    checkpoint(
        {
            "id": "P03_START",
            "status": "RUNNING",
            "baseline_tests": 125,
            "resource_limits": {
                "downloads_bytes": 512 * 1024**2,
                "disk_bytes": 2 * 1024**3,
                "torch_gpu_fraction": 0.45,
                "training": False,
            },
        },
        (
            "Audit small-face development misses, then smoke-test SCRFD1280/1536. Use "
            "cached weights/development data only; no final inference yet."
        ),
    )
    print({"protected_prior_files": len(files), "priority": "small-face recall"}, flush=True)


if __name__ == "__main__":
    initialize()
