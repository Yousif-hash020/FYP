"""Bind extended phone experiments without widening legacy pilot limits."""

import json
from pathlib import Path

from phone_training.data import digest


def execution_limits(config):
    profile = config.get("execution_profile", "pilot_v1")
    if not isinstance(profile, str) or profile not in (
        "pilot_v1",
        "convergence_v1",
        "resolution_v1",
    ):
        raise ValueError("Unsupported execution profile")
    if profile == "pilot_v1":
        return {
            "max_steps": (1, 200),
            "epochs": (1, 3),
            "checkpoint_every_steps": (1, 50),
            "early_stopping_patience": (1, 3),
            "gpu_memory_budget_mib": (256, 3072),
        }
    if config.get("anchor_profile", "torchvision_default") != "torchvision_default":
        raise ValueError("Extended phone experiments require original anchors")
    size = 512 if profile == "resolution_v1" else 320
    if config["image_size"] != size or config["checkpoint_every_steps"] != 200:
        raise ValueError(f"{profile} requires {size}px and checkpoint interval 200")
    return {
        "max_wall_seconds": (1, 1200 if profile == "resolution_v1" else 600),
        "max_steps": (1, 1200),
        "epochs": (1, 20),
        "checkpoint_every_steps": (200, 200),
        "early_stopping_patience": (1, 4),
        "gpu_memory_budget_mib": (256, 2048),
    }


def authorize(config, *, budget_path, config_path, dataset_path, weights_path, run_path):
    if config.get("execution_profile", "pilot_v1") == "pilot_v1":
        if budget_path is not None:
            raise ValueError("Explicit extended budget is scoped to convergence_v1")
        return None
    execution_limits(config)
    resolution = config["execution_profile"] == "resolution_v1"
    label = "Resolution" if resolution else "Convergence"
    if budget_path is None:
        raise ValueError(f"{label} run requires its separately approved budget")
    budget = json.loads(Path(budget_path).read_text(encoding="utf-8"))
    if (
        budget.get("approval_status") != "APPROVED"
        or not isinstance(budget.get("approval_evidence"), str)
        or not budget["approval_evidence"].strip()
    ):
        raise ValueError(f"{label} budget is not approved")
    purpose = (
        "ONE_HIGHER_RESOLUTION_PHONE_RUN" if resolution else "ONE_DEFAULT_ANCHOR_CONVERGENCE_RUN"
    )
    if (
        budget.get("purpose") != purpose
        or type(budget.get("maximum_training_runs")) is not int
        or budget.get("maximum_training_runs") != 1
        or type(budget.get("additional_download_bytes")) is not int
        or budget.get("additional_download_bytes") != 0
        or type(budget.get("additional_disk_budget_bytes")) is not int
        or not 0 < budget["additional_disk_budget_bytes"] <= 1024**3
    ):
        raise ValueError(f"Invalid {label.lower()} authorization envelope")
    for key, budget_key, maximum in (
        ("max_steps", "maximum_optimizer_steps", 1200),
        ("epochs", "maximum_epochs", 20),
        ("max_wall_seconds", "maximum_gpu_wall_seconds", 1200 if resolution else 600),
        ("gpu_memory_budget_mib", "gpu_allocation_cap_mib", 2048),
    ):
        limit = budget.get(budget_key)
        if type(limit) is not int or not config[key] <= limit <= maximum:
            raise ValueError("Config exceeds the approved convergence budget")
    if Path(run_path).resolve() != Path(budget["run_directory"]).resolve():
        raise ValueError("Approval is bound to one run directory")
    for path, key in (
        (config_path, "config_sha256"),
        (dataset_path, "dataset_sha256"),
        (weights_path, "pretrained_weights_sha256"),
    ):
        if digest(Path(path)) != budget[key]:
            raise ValueError("Approved convergence input hash mismatch")
    return budget
