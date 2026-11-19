"""Append-only blocker-resolution evidence; no shared application access."""

import json
from hashlib import sha256

from bootstrap import ROOT

OUT = ROOT / "reports/optimization-pass-05"
LOCAL = ROOT / ".local/optimization-pass-05"
P03 = ROOT / "reports/optimization-pass-03"
D03 = ROOT / ".local/optimization-pass-03"


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def sha(path):
    return sha256(path.read_bytes()).hexdigest()


def save(name, value):
    path = OUT / name
    if path.exists():
        raise ValueError("Preserve existing pass05 evidence: " + name)
    path.write_text(json.dumps(value, indent=2, allow_nan=False) + "\n", encoding="utf-8")


def checkpoint(experiment, action):
    path = ROOT / "reports/optimization_progress.json"
    data = read(path)
    data.setdefault("experiments_pass05", []).append(experiment)
    data["next_action"] = action
    path.write_text(json.dumps(data, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    (ROOT / "reports/NEXT_ACTION.md").write_text(action + "\n", encoding="utf-8")


def joint_cause(reference_ok, probe_ok, similarity_accepts=None):
    """Disjoint accounting; never attribute joint failure solely to enrollment."""
    if not reference_ok and not probe_ok:
        return "REFERENCE_AND_PROBE_UNAVAILABLE"
    if not reference_ok:
        return "REFERENCE_ONLY_UNAVAILABLE"
    if not probe_ok:
        return "PROBE_ONLY_UNAVAILABLE"
    if similarity_accepts is None:
        raise ValueError("Available attempt requires a measured similarity outcome")
    return "ACCEPTED" if similarity_accepts else "SIMILARITY_REJECTED"
