"""Read-only local ML preflight. No package/model/data download or training occurs."""

import argparse
import csv
import importlib.metadata
import importlib.util
import io
import json
import os
import platform
import shutil
import subprocess
import sys
from pathlib import Path

from pydantic import BaseModel, ValidationError

from neuroproctor.modules.analysis.training import (
    CheckpointManifest,
    DatasetManifest,
    TrainingConfig,
    metadata_sha256,
    validate_resume,
    validate_training_inputs,
    verify_dataset_bytes,
)

MAX_METADATA_BYTES = 8_388_608


def read_metadata[Metadata: BaseModel](path: Path, model: type[Metadata]) -> Metadata:
    with path.open("rb") as stream:
        data = stream.read(MAX_METADATA_BYTES + 1)
    if len(data) > MAX_METADATA_BYTES:
        raise ValueError("Metadata exceeds the 8 MiB input limit")
    return model.model_validate_json(data)


def package_status(name: str) -> dict[str, str | None]:
    # Distribution metadata and module discovery do not import framework/native code.
    available = importlib.util.find_spec(name) is not None
    try:
        version = importlib.metadata.version(name) if available else None
    except importlib.metadata.PackageNotFoundError:
        version = None
    return {
        "status": "INSTALLED_NOT_PROBED" if available else "ABSENT",
        "version": version,
    }


def gpu_inventory() -> dict[str, object]:
    executable = shutil.which("nvidia-smi")
    if executable is None:
        return {"status": "TOOL_ABSENT", "devices": []}
    try:
        result = subprocess.run(  # noqa: S603 -- fixed read-only arguments, no shell
            [
                executable,
                "--query-gpu=name,memory.total,driver_version",
                "--format=csv,noheader,nounits",
            ],
            capture_output=True,
            text=True,
            timeout=5,
            check=True,
        )
        if len(result.stdout) > 32_768:
            raise ValueError("GPU inventory output exceeds its limit")
        rows = list(csv.reader(io.StringIO(result.stdout)))
        devices = [
            {
                "name": row[0].strip(),
                "memory_mib": int(row[1]),
                "driver": row[2].strip(),
            }
            for row in rows
            if len(row) == 3
        ]
        return {"status": "HARDWARE_ONLY", "devices": devices}
    except (OSError, subprocess.SubprocessError, ValueError):
        return {"status": "QUERY_FAILED", "devices": []}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--disk-root", type=Path, default=Path.cwd())
    parser.add_argument("--config", type=Path)
    parser.add_argument("--dataset", type=Path)
    parser.add_argument("--data-root", type=Path)
    parser.add_argument("--checkpoint", type=Path)
    args = parser.parse_args(argv)
    if bool(args.config) != bool(args.dataset) or (
        (args.checkpoint or args.data_root) and not args.config
    ):
        parser.error(
            "--config and --dataset are required together for input/resume validation"
        )
    try:
        disk = shutil.disk_usage(args.disk_root)
        torch = package_status("torch")
        result: dict[str, object] = {
            "schema_version": "1",
            "python": platform.python_version(),
            "platform": platform.system(),
            "cpu_count": os.cpu_count(),
            "disk_free_bytes": disk.free,
            "framework": torch,
            "numpy": package_status("numpy"),
            "gpu": gpu_inventory(),
            "training_readiness": (
                "BLOCKED_FRAMEWORK_ABSENT"
                if torch["status"] == "ABSENT"
                else "RUNTIME_NOT_PROBED"
            ),
            "model_runtime": "NOT_CONFIGURED",
            "registry_acceptance": "NOT_CHECKED",
            "training_smoke": "NOT_RUN",
            "training_adapter": "NOT_IMPLEMENTED",
            "dataset_rights_and_labels": "NOT_INDEPENDENTLY_VERIFIED",
            "downloads_performed": False,
            "training_performed": False,
        }
        if args.config and args.dataset:
            config = read_metadata(args.config, TrainingConfig)
            dataset = read_metadata(args.dataset, DatasetManifest)
            validate_training_inputs(config, dataset)
            result["input_metadata"] = {
                "status": "VALID",
                "config_sha256": metadata_sha256(config),
                "dataset_manifest_sha256": metadata_sha256(dataset),
                "samples": len(dataset.samples),
                "data_bytes": "NOT_CHECKED",
            }
            if args.data_root:
                result["verified_dataset_bytes"] = verify_dataset_bytes(
                    args.data_root, dataset
                )
            if args.checkpoint:
                if torch["version"] is None:
                    raise ValueError("Resume requires an installed framework version")
                checkpoint = read_metadata(args.checkpoint, CheckpointManifest)
                validate_resume(
                    config, dataset, checkpoint, framework_version=torch["version"]
                )
                result["checkpoint_compatibility"] = "MATCHED_METADATA_ONLY"
        print(json.dumps(result, indent=2))
        # This software foundation never claims actual runtime or training readiness.
        return 2
    except (OSError, ValueError, ValidationError) as exc:
        print(json.dumps({"status": "INVALID_INPUT", "error_type": type(exc).__name__}))
        return 1


if __name__ == "__main__":
    sys.exit(main())
