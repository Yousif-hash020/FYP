"""Audit saved optimizer schedules and curves without media, inference or GPU use."""

import argparse
import json
import math
from pathlib import Path
from statistics import mean

from phone_training.data import digest


def scalar(node):
    if "value" in node:
        return node["value"]
    if "dict" in node:
        return {scalar(k): scalar(v) for k, v in node["dict"]}
    if "list" in node:
        return [scalar(v) for v in node["list"]]
    if "tuple" in node:
        return tuple(scalar(v) for v in node["tuple"])
    raise ValueError("Expected scalar scheduler state, not checkpoint tensors")


def audit(run):
    report = json.loads((run / "report.json").read_text(encoding="utf-8"))
    config = json.loads((run / "source/training-config.json").read_text(encoding="utf-8"))
    progress = report["progress"]
    pointer = json.loads((run / "latest.json").read_text(encoding="utf-8"))
    name = pointer["generation"]
    if not name.startswith("checkpoint-") or Path(name).name != name:
        raise ValueError("Invalid checkpoint generation")
    generation = run / name
    metadata = generation / "state.json"
    if digest(metadata) != pointer["metadata_sha256"]:
        raise ValueError("Checkpoint metadata changed")
    payload = json.loads(metadata.read_text(encoding="utf-8"))
    if payload["bindings"] != report["bindings"]:
        raise ValueError("Checkpoint/report bindings differ")
    if digest(generation / "state.safetensors") != payload["tensors_sha256"]:
        raise ValueError("Checkpoint tensors changed")
    state = {scalar(k): v for k, v in payload["state"]["dict"]}
    scheduler = scalar(state["scheduler"])
    if scheduler["last_epoch"] != progress["steps"] or scheduler["T_max"] != config["max_steps"]:
        raise ValueError("Schedule state does not match the training report")
    expected_lr = (
        config["learning_rate"]
        * (1 + math.cos(math.pi * progress["steps"] / config["max_steps"]))
        / 2
    )
    actual_lr = scheduler["_last_lr"][0]
    if not math.isclose(expected_lr, actual_lr, rel_tol=1e-9, abs_tol=1e-12):
        raise ValueError("Unexpected cosine scheduler state")
    curves = []
    for result in progress["validation"]:
        losses = [h["loss"] for h in progress["history"] if h["epoch"] == result["epoch"]]
        if not losses or not all(math.isfinite(x) for x in losses):
            raise ValueError("Missing or nonfinite training history")
        curves.append(
            {
                "epoch": result["epoch"],
                "optimizer_updates": len(losses),
                "mean_augmented_training_loss": mean(losses),
                "validation_ap50": result["ap50"],
                "validation_box_f1": result["box_f1"],
                "validation_box_recall": result["box_recall"],
            }
        )
    best = max(progress["validation"], key=lambda v: v["ap50"])
    return {
        "run_directory": str(run),
        "report_sha256": digest(run / "report.json"),
        "dataset_sha256": report["bindings"]["dataset"],
        "stop_reason": report["stop_reason"],
        "steps": progress["steps"],
        "maximum_steps": config["max_steps"],
        "completed_epochs": progress["epoch"],
        "maximum_epochs": config["epochs"],
        "initial_learning_rate": config["learning_rate"],
        "verified_final_learning_rate": actual_lr,
        "final_learning_rate_fraction": actual_lr / config["learning_rate"],
        "selected_epoch": best["epoch"],
        "best_ap50_at_final_observed_epoch": best["epoch"] == curves[-1]["epoch"],
        "epoch_curves": curves,
        "convergence": "NOT_ESTABLISHED",
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run", type=Path, action="append", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        raise ValueError("Preserve prior audit evidence")
    result = {
        "status": "SAVED_OPTIMIZATION_EVIDENCE_ONLY",
        "runs": [audit(run) for run in args.run],
        "new_training_or_inference_runs": 0,
        "media_opened": False,
        "gpu_used": False,
        "test_access": False,
        "model_acceptance": "NOT_EVALUATED",
        "interpretation": (
            "The three-epoch ceiling and nearly exhausted cosine schedule do not establish "
            "convergence. Final-epoch AP50 peaks support testing a longer optimization recipe, "
            "not a claim that more epochs will improve independent quality. Augmented training "
            "loss is not a fixed training-set accuracy or an independent generalization measure."
        ),
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
