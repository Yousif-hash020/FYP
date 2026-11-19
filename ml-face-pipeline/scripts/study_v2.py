"""Immutable v2 evidence helpers; no access to application services."""

import hashlib
import json

from bootstrap import ROOT

REPORT = ROOT / "reports/independent-v2"
LOCAL = ROOT / ".local/independent-v2"
V1 = ROOT / "reports/independent-v1"
DATA1 = ROOT / ".local/independent-v1"


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def save(name, value):
    path = REPORT / name
    if path.exists():
        raise ValueError(f"Preserve existing v2 evidence: {name}")
    path.write_text(json.dumps(value, indent=2, allow_nan=False) + "\n", encoding="utf-8")


def load(name, folder=REPORT):
    return json.loads((folder / name).read_text(encoding="utf-8"))


def assert_v1():
    original = load("v1-immutable-baseline.json")
    changed = [name for name, digest in original.items() if sha(ROOT / name) != digest]
    if changed:
        raise ValueError(f"Independent-v1 evidence changed: {changed}")
