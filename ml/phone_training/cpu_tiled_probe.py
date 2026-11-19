"""One frozen CPU crop experiment, reusing verified full-frame development predictions."""

import argparse
import json
import shutil
import time
from pathlib import Path

from phone_training.data import digest, safe_path
from phone_training.metrics import evaluate
from phone_training.model_factory import build_detector
from phone_training.provenance import snapshot
from phone_training.tiled_inference import crop_windows, merge_predictions, remap_predictions
from phone_training.validation_diagnostics import diagnose


def validate_policy(policy):
    required = {
        "schema_version": "1",
        "purpose": "EXPLORATORY_DEVELOPMENT_CPU_TILED_INFERENCE_ONLY",
        "image_size": 320,
        "training_epoch": 2,
        "grid": "2x2_overlap_quarter_tile_v1",
        "cached_full_frame_predictions": True,
        "new_crop_forward_passes_per_image": 4,
        "maximum_forward_passes": 248,
        "maximum_wall_seconds": 240,
        "maximum_output_bytes": 64 * 1024**2,
        "cpu_threads": 2,
        "merge_nms_iou": 0.5,
        "maximum_merged_detections": 300,
        "score_threshold": 0.5,
        "iou_threshold": 0.5,
        "area_reference_size": 320,
        "fixed_small_objects": 21,
        "test_access": False,
        "training_runs": 0,
        "gpu_use": False,
        "downloads": 0,
    }
    if any(type(policy.get(k)) is not type(v) or policy[k] != v for k, v in required.items()):
        raise ValueError("Policy differs from the single bounded CPU experiment")


def run(policy_path, output):
    started = time.monotonic()
    policy = json.loads(policy_path.read_text(encoding="utf-8"))
    validate_policy(policy)
    if output.exists():
        raise ValueError("Preserve previous experiment outputs")
    if shutil.disk_usage(output.parent).free < 20 * 1024**3:
        raise ValueError("Insufficient output disk")
    paths = {}
    for name in ("dataset", "checkpoint", "baseline", "cohorts"):
        path = Path(policy[f"{name}_path"])
        if digest(path) != policy[f"{name}_sha256"]:
            raise ValueError(f"Frozen {name} changed")
        paths[name] = path
    dataset = json.loads(paths["dataset"].read_text(encoding="utf-8"))
    baseline = json.loads(paths["baseline"].read_text(encoding="utf-8"))
    cohorts = json.loads(paths["cohorts"].read_text(encoding="utf-8"))
    baseline_diagnostics = diagnose(dataset, baseline, image_size=320)
    if baseline_diagnostics["box_recall_by_resized_area"]["small"]["ground_truth_boxes"] != 21:
        raise ValueError("Fixed small cohort changed")
    validation = [r for r in dataset["samples"] if r["split"] == "validation"]
    if len(validation) != 62 or sorted(r["id"] for r in validation) != cohorts["validation_ids"]:
        raise ValueError("Expected exactly the frozen development images")
    if set(cohorts["legacy52_ids"]) & set(cohorts["new10_ids"]):
        raise ValueError("Development cohorts overlap")
    root = paths["dataset"].parents[1]
    source_rows = {r["id"]: r for r in baseline["samples"]}
    import torch
    from PIL import Image
    from safetensors.torch import load_file
    from torchvision.transforms.functional import pil_to_tensor

    torch.set_num_threads(2)
    torch.manual_seed(24023)
    model = build_detector(
        {"architecture": "ssdlite320_mobilenet_v3_large", "image_size": 320}
    ).eval()
    model.load_state_dict(load_file(str(paths["checkpoint"]), device="cpu"), strict=True)
    output.mkdir()
    provenance = snapshot(output, policy_path, paths["dataset"], resume=False)
    (output / "policy.json").write_bytes(policy_path.read_bytes())
    report = {
        "status": "INCOMPLETE_NOT_EVALUATED",
        "scope": "REPEATED_DEVELOPMENT_EXPLORATORY_CPU_INFERENCE",
        "policy": policy,
        "policy_sha256": digest(policy_path),
        "source_binding": provenance,
        "completed_images": 0,
        "new_forward_passes": 0,
        "cached_full_frame_views": 62,
        "training_runs": 0,
        "optimizer_updates": 0,
        "gpu_used": False,
        "test_media_access": False,
        "download_bytes": 0,
        "model_acceptance": "NOT_EVALUATED",
        "automatic_promotion": False,
        "profiles": {},
    }
    samples, control, timings = [], [], []

    def check_budget():
        if time.monotonic() - started >= policy["maximum_wall_seconds"]:
            raise RuntimeError("CPU time limit reached; no partial score")
        if report["new_forward_passes"] >= policy["maximum_forward_passes"]:
            raise RuntimeError("CPU forward limit reached; no additional inference")

    try:
        with torch.inference_mode():
            for row in validation:
                check_budget()
                tick = time.monotonic()
                path = safe_path(root, row["relative_path"])
                if digest(path) != row["sha256"]:
                    raise ValueError("Development image changed")
                with Image.open(path) as opened:
                    if opened.size != (row["width"], row["height"]):
                        raise ValueError("Development dimensions changed")
                    pixels = pil_to_tensor(opened.convert("RGB")).float() / 255
                full = source_rows[row["id"]]
                candidates = list(full["predictions"])
                control.append({**full, "predictions": merge_predictions(candidates)})
                for window in crop_windows(row["width"], row["height"]):
                    check_budget()
                    left, top, right, bottom = window
                    prediction = model([pixels[:, top:bottom, left:right]])[0]
                    report["new_forward_passes"] += 1
                    keep = prediction["labels"] == 77
                    candidates.extend(
                        remap_predictions(
                            prediction["boxes"][keep].tolist(),
                            prediction["scores"][keep].tolist(),
                            window,
                        )
                    )
                samples.append({**full, "predictions": merge_predictions(candidates)})
                timings.append(time.monotonic() - tick)
                report["completed_images"] += 1
                if report["completed_images"] % 10 == 0:
                    print(
                        json.dumps(
                            {
                                "completed_images": report["completed_images"],
                                "forwards": report["new_forward_passes"],
                                "seconds": time.monotonic() - started,
                            }
                        ),
                        flush=True,
                    )
        if time.monotonic() - started >= policy["maximum_wall_seconds"]:
            raise RuntimeError("CPU time limit reached; no partial score")
        if report["new_forward_passes"] != 248 or len(samples) != 62:
            raise RuntimeError("Incomplete crop experiment")
        for name, rows in (
            ("full_frame_original", baseline["samples"]),
            ("full_frame_same_merge_nms", control),
            ("global_plus_four_tiles", samples),
        ):
            metrics = {**evaluate(rows), "epoch": policy["training_epoch"]}
            saved = {"metrics": metrics, "samples": rows}
            diagnostics = diagnose(dataset, saved, image_size=320)
            raw = json.dumps(saved, indent=2)
            if len(raw.encode("utf-8")) > 8 * 1024**2:
                raise ValueError("Prediction output exceeds bound")
            prediction_path = output / f"{name}.json"
            prediction_path.write_text(raw, encoding="utf-8")
            profile = {
                "merged62": metrics,
                "fixed_area_recall": diagnostics["box_recall_by_resized_area"],
                "predictions_sha256": digest(prediction_path),
            }
            for label, key in (("legacy52", "legacy52_ids"), ("new10", "new10_ids")):
                subset = [r for r in rows if r["id"] in set(cohorts[key])]
                if len(subset) != len(cohorts[key]):
                    raise ValueError("Incomplete reporting cohort")
                profile[label] = evaluate(subset)
            report["profiles"][name] = profile
        report["additional_crop_decode_forward_merge_seconds_mean"] = sum(timings) / len(timings)
        report["live_views_required_per_image"] = 5
        report["latency_limit"] = (
            "Cached global reused; timings exclude global forward, not live FPS"
        )
        report["status"] = "COMPLETED_EXPLORATORY_NOT_ACCEPTED"
    except Exception as exc:
        report["failure"] = f"{type(exc).__name__}: {exc}"
        raise
    finally:
        report["elapsed_seconds"] = time.monotonic() - started
        report["limitations"] = [
            "Same repeatedly used development cohort; no independent acceptance evidence",
            "Slicing and merge NMS alter predictions and can increase FP or split objects",
            "Fixed21small truth and320px area buckets retained; no threshold or tiling sweep",
            "One existing320px checkpoint only; no slice-aware training or new weights",
            "No real-video test, no production wiring and no accepted artifact",
        ]
        (output / "probe-report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
        size = sum(p.stat().st_size for p in output.rglob("*") if p.is_file())
        if size > policy["maximum_output_bytes"]:
            raise RuntimeError("Probe output exceeded disk bound")
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--policy", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    report = run(args.policy, args.output)
    print(json.dumps({"status": report["status"], "seconds": report["elapsed_seconds"]}))


if __name__ == "__main__":
    main()
