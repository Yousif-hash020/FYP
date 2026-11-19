"""Bounded CPU inference comparison on frozen development data; never training/test."""

import argparse
import json
import shutil
import time
from pathlib import Path

from phone_training.data import digest, safe_path
from phone_training.metrics import evaluate
from phone_training.model_factory import build_detector
from phone_training.validation_diagnostics import diagnose


def run(output):
    started = time.monotonic()
    if output.exists():
        raise ValueError("Preserve prior probe outputs")
    if shutil.disk_usage("D:/").free < 20 * 1024**3:
        raise ValueError("Insufficient free disk")
    root = Path("D:/NeuroProctorML/datasets/phone-openimages-v1")
    dataset_path = root / "small-phone-v1/reviewed-dataset-v1.json"
    checkpoint = Path("D:/NeuroProctorML/runs/phone-convergence-20261024-01/best.safetensors")
    cohort_path = Path("ml/configs/phone-development-cohorts-v1.json")
    for path, expected in (
        (dataset_path, "2d105780f9be0771cbae2003b4d1c93b7fc8945dc8a311c2c9003b468406741d"),
        (checkpoint, "ec13da64a0632e9cad0020f23751cf69d541beec7ffda2d38814832b178a1855"),
        (cohort_path, "b6f4b9fbfdadacc6e74ac435bf9776478c51e499ad0ea7fea4b0e77ab395baa4"),
    ):
        if digest(path) != expected:
            raise ValueError("Frozen CPU probe input changed")
    dataset = json.loads(dataset_path.read_text(encoding="utf-8"))
    cohorts = json.loads(cohort_path.read_text(encoding="utf-8"))
    validation = [r for r in dataset["samples"] if r["split"] == "validation"]
    if len(validation) != 62 or sorted(r["id"] for r in validation) != cohorts["validation_ids"]:
        raise ValueError("CPU probe must cover exactly the frozen development cohort")
    import torch
    from PIL import Image
    from safetensors.torch import load_file
    from torchvision.transforms.functional import pil_to_tensor

    torch.set_num_threads(2)
    state = load_file(str(checkpoint), device="cpu")
    output.mkdir(parents=True)
    report = {
        "status": "INCOMPLETE_NOT_EVALUATED",
        "scope": "EXPLORATORY_DEVELOPMENT_CPU_INFERENCE_ONLY",
        "checkpoint_sha256": digest(checkpoint),
        "dataset_sha256": digest(dataset_path),
        "cohorts_sha256": digest(cohort_path),
        "maximum_seconds": 180,
        "maximum_images": 124,
        "cpu_threads": 2,
        "training_runs": 0,
        "optimizer_updates": 0,
        "gpu_used": False,
        "test_media_access": False,
        "downloads": 0,
        "area_reference_image_size": 320,
        "score_threshold": 0.5,
        "iou_threshold": 0.5,
        "profiles": {},
        "model_acceptance": "NOT_EVALUATED",
    }
    try:
        for size in (320, 512):
            torch.manual_seed(24023)
            model = build_detector(
                {"architecture": "ssdlite320_mobilenet_v3_large", "image_size": size}
            ).eval()
            model.load_state_dict(state, strict=True)
            samples = []
            tick = time.monotonic()
            with torch.inference_mode():
                for row in validation:
                    if time.monotonic() - started >= 180:
                        raise RuntimeError("CPU probe wall budget exhausted; no partial score")
                    path = safe_path(root, row["relative_path"])
                    if digest(path) != row["sha256"]:
                        raise ValueError("Development image changed")
                    with Image.open(path) as opened:
                        pixels = pil_to_tensor(opened.convert("RGB")).float() / 255
                    prediction = model([pixels])[0]
                    keep = prediction["labels"] == 77
                    boxes = prediction["boxes"][keep].tolist()
                    scores = prediction["scores"][keep].tolist()
                    truth = torch.tensor(row["boxes"], dtype=torch.float32).reshape(-1, 4)
                    truth *= torch.tensor([row["width"], row["height"]] * 2)
                    samples.append(
                        {
                            "id": row["id"],
                            "boxes": truth.tolist(),
                            "predictions": [
                                {"box": box, "score": score}
                                for box, score in zip(boxes, scores, strict=True)
                            ],
                        }
                    )
            metrics = evaluate(samples, score_threshold=0.5, iou_threshold=0.5)
            metrics["epoch"] = 2  # Training checkpoint epoch, not a new training/evaluation epoch.
            saved = {"metrics": metrics, "samples": samples}
            raw = json.dumps(saved, indent=2)
            if len(raw.encode("utf-8")) > 8 * 1024**2:
                raise ValueError("CPU probe prediction output exceeds its bound")
            (output / f"cpu-{size}.json").write_text(raw, encoding="utf-8")
            diagnostics = diagnose(dataset, saved, image_size=320)
            legacy = set(cohorts["legacy52_ids"])
            subsets = {
                "legacy52": [r for r in samples if r["id"] in legacy],
                "new_small10": [r for r in samples if r["id"] not in legacy],
            }
            report["profiles"][str(size)] = {
                "merged62": metrics,
                **{name: evaluate(rows) for name, rows in subsets.items()},
                "fixed_reference_area_recall": diagnostics["box_recall_by_resized_area"],
                "decode_and_forward_seconds": time.monotonic() - tick,
                "predictions_sha256": digest(output / f"cpu-{size}.json"),
            }
            print(json.dumps({"completed_size": size, "metrics": metrics}), flush=True)
        report["status"] = "COMPLETED_EXPLORATORY_NOT_ACCEPTED"
    finally:
        report["elapsed_seconds"] = time.monotonic() - started
        report["limitations"] = [
            "Development data only; no independent test, acceptance or automatic promotion",
            "CPU320 provides a device-matched control; compare saved GPU320 separately",
            "Changing inference resolution does not establish benefit from training at512",
            "Area buckets remain fixed at320px; actual small-object AP is unimplemented",
            "Decode/forward time is not deployment latency or a controlled FPS benchmark",
        ]
        (output / "probe-report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    result = run(args.output)
    print(json.dumps({"status": result["status"], "seconds": result["elapsed_seconds"]}))


if __name__ == "__main__":
    main()
