"""Capture exact local training source/config bytes before a future experiment."""

import json
from pathlib import Path

from phone_training.data import canonical_hash, digest


def snapshot(run: Path, config: Path, dataset: Path, *, resume: bool):
    package = Path(__file__).parent
    sources = {p.name: p.read_bytes() for p in sorted(package.glob("*.py"))}
    if sum(map(len, sources.values())) > 2 * 1024**2:
        raise ValueError("Source snapshot exceeds bound")
    import hashlib

    binding = {
        "sources": {name: hashlib.sha256(raw).hexdigest() for name, raw in sources.items()},
        "config_file_sha256": digest(config),
        "dataset_file_sha256": digest(dataset),
    }
    marker = run / "source-provenance.json"
    if resume:
        if json.loads(marker.read_text(encoding="utf-8")) != binding:
            raise ValueError("Training source/config/data changed since checkpoint")
    else:
        destination = run / "source"
        destination.mkdir()
        for name, raw in sources.items():
            (destination / name).write_bytes(raw)
        (destination / "training-config.json").write_bytes(config.read_bytes())
        marker.write_text(json.dumps(binding, indent=2), encoding="utf-8")
    return canonical_hash(binding)
