"Append-only data-first pass helpers; runtime and opened finals are untouched."

import json
from hashlib import sha256

from bootstrap import ROOT

OUT = ROOT / "reports/optimization-pass-04"
LOCAL = ROOT / ".local/optimization-pass-04"
OLD = ROOT / "reports/optimization-pass-03"
DATA = ROOT / ".local/optimization-pass-03"
V2 = ROOT / ".local/independent-v2"


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def sha(path):
    return sha256(path.read_bytes()).hexdigest()


def save(name, value):
    path = OUT / name
    if path.exists():
        raise ValueError("Preserve completed pass04 evidence: " + name)
    path.write_text(json.dumps(value, indent=2, allow_nan=False) + "\n", encoding="utf-8")


def checkpoint(experiment, next_action):
    path = ROOT / "reports/optimization_progress.json"
    value = read(path)
    value.setdefault("experiments_pass04", []).append(experiment)
    value["next_action"] = next_action
    path.write_text(json.dumps(value, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    (ROOT / "reports/NEXT_ACTION.md").write_text(next_action + "\n", encoding="utf-8")


def need_detail(faces):
    """One frozen scene rule, based solely on first-pass detections."""
    confident = [f for f in faces if f["confidence"] >= 0.35]
    return not confident or any(
        min(f["bbox"][2] - f["bbox"][0], f["bbox"][3] - f["bbox"][1]) < 32 for f in confident
    )
