"""Atomic generation checkpoints: safetensors + JSON, no executable pickle.

Only load self-produced checkpoints in an operator-owned directory. Hashes detect
corruption, not an attacker who can replace both files and their manifest.
"""

import json
import os
from pathlib import Path
from uuid import uuid4

from phone_training.data import digest, safe_path


def save(root: Path, state: dict, *, bindings: dict) -> Path:
    import torch
    from safetensors.torch import save_file

    root.mkdir(parents=True, exist_ok=True)
    tensors = {}

    def encode(value):
        if isinstance(value, torch.Tensor):
            key = f"t{len(tensors)}"
            tensors[key] = value.detach().cpu().contiguous().clone()
            return {"tensor": key}
        if isinstance(value, dict):
            return {"dict": [[encode(k), encode(v)] for k, v in value.items()]}
        if isinstance(value, (tuple, list)):
            return {"tuple" if isinstance(value, tuple) else "list": [encode(v) for v in value]}
        if value is None or type(value) in (str, int, float, bool):
            return {"value": value}
        raise ValueError(f"Unsupported checkpoint type {type(value).__name__}")

    token = uuid4().hex
    generation = root / f"checkpoint-{token}"
    # The unique generation is invisible to readers until latest.json is replaced.
    # Avoid renaming a directory containing newly scanned files on Windows.
    generation.mkdir()
    tree = encode(state)
    save_file(tensors, str(generation / "state.safetensors"))
    payload = {
        "schema_version": "1",
        "bindings": bindings,
        "state": tree,
        "tensors_sha256": digest(generation / "state.safetensors"),
    }
    metadata = generation / "state.json"
    metadata.write_text(json.dumps(payload, allow_nan=False), encoding="utf-8")
    pointer = root / f".latest-{token}.json"
    pointer.write_text(
        json.dumps(
            {"generation": generation.name, "metadata_sha256": digest(generation / "state.json")}
        ),
        encoding="utf-8",
    )
    os.replace(pointer, root / "latest.json")
    return generation


def load(root: Path, *, bindings: dict) -> dict:
    from safetensors.torch import load_file

    pointer = json.loads((root / "latest.json").read_text(encoding="utf-8"))
    generation = safe_path(root, pointer["generation"])
    metadata = generation / "state.json"
    if metadata.stat().st_size > 8 * 1024**2 or digest(metadata) != pointer["metadata_sha256"]:
        raise ValueError("Checkpoint metadata integrity mismatch")
    payload = json.loads(metadata.read_text(encoding="utf-8"))
    if payload["schema_version"] != "1" or payload["bindings"] != bindings:
        raise ValueError("Checkpoint config/data/framework mismatch")
    tensor_path = generation / "state.safetensors"
    if (
        tensor_path.stat().st_size > 256 * 1024**2
        or digest(tensor_path) != payload["tensors_sha256"]
    ):
        raise ValueError("Checkpoint tensor integrity mismatch")
    tensors = load_file(str(tensor_path), device="cpu")

    def decode(node):
        if len(node) != 1:
            raise ValueError("Invalid checkpoint node")
        if "tensor" in node:
            return tensors[node["tensor"]]
        if "dict" in node:
            return {decode(k): decode(v) for k, v in node["dict"]}
        if "tuple" in node:
            return tuple(decode(v) for v in node["tuple"])
        if "list" in node:
            return [decode(v) for v in node["list"]]
        if "value" in node and (
            node["value"] is None or type(node["value"]) in (str, int, float, bool)
        ):
            return node["value"]
        raise ValueError("Unknown checkpoint node")

    return decode(payload["state"])
