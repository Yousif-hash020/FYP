"""One bounded GPU evaluation on existing development labels; never final acceptance.

No test image pixels are read. Threshold selection uses validation only. This
cohort influenced earlier experiments, so its results cannot clear the new gate.
"""

import json
import os
import time
from pathlib import Path

os.environ.setdefault("YOLO_AUTOINSTALL", "false")
os.environ.setdefault(
    "YOLO_CONFIG_DIR", str(Path(".local_ai_staging/sania_surveillance/settings").resolve())
)

import numpy as np  # noqa: E402
import torch  # noqa: E402
from PIL import Image  # noqa: E402

from monitoring.sania import SaniaPhoneDetector  # noqa: E402
from phone_training.data import digest, safe_path  # noqa: E402
from phone_training.metrics import evaluate, iou  # noqa: E402

DATASET_SHA = "2d105780f9be0771cbae2003b4d1c93b7fc8945dc8a311c2c9003b468406741d"


def main():
    root = Path("D:/NeuroProctorML/datasets/phone-openimages-v1")
    path = root / "small-phone-v1/reviewed-dataset-v1.json"
    if digest(path) != DATASET_SHA:
        raise ValueError("Frozen development dataset changed")
    rows = [r for r in json.loads(path.read_text())["samples"] if r["split"] == "validation"]
    if len(rows) != 62:
        raise ValueError("Unexpected validation cohort")
    # Validate all selected paths before initializing the GPU model.
    for row in rows:
        if digest(safe_path(root, row["relative_path"])) != row["sha256"]:
            raise ValueError("Validation media digest mismatch")
    if not torch.cuda.is_available():
        raise RuntimeError("GPU-first development probe requires CUDA")
    torch.set_num_threads(2)
    torch.cuda.set_per_process_memory_fraction(0.5, 0)
    torch.cuda.reset_peak_memory_stats()
    detector = SaniaPhoneDetector(
        Path(".local_ai_staging/sania_surveillance/original_models/best_yolov12.pt"),
        device="cuda:0",
        confidence=0.001,
    )
    samples, latencies = [], []
    deadline = time.monotonic() + 120
    for row in rows:
        if time.monotonic() > deadline:
            raise TimeoutError("Development probe exceeded two-minute GPU budget")
        with Image.open(safe_path(root, row["relative_path"])) as im:
            rgb = np.array(im.convert("RGB"))
        tick = time.perf_counter()
        predictions = detector.detect(rgb)
        torch.cuda.synchronize()
        latencies.append(time.perf_counter() - tick)
        samples.append({"id": row["id"], "boxes": row["boxes"], "predictions": predictions})
    thresholds = [0.1, 0.25, 0.5, 0.75, 0.8]
    comparison = [evaluate(samples, score_threshold=t) for t in thresholds]
    selected = max(
        comparison, key=lambda r: (r["box_f1"] or 0, r["box_precision"], r["score_threshold"])
    )
    threshold = selected["score_threshold"]
    small = []
    for row in samples:
        # Preserve non-small matches first; then score the remaining small GT.
        # matching() doesn't expose GT identity. Explicitly rematch to measure
        # small GT recall without treating predictions as annotations.
        used = set()
        hits = set()
        for prediction in sorted(row["predictions"], key=lambda p: -p["score"]):
            if prediction["score"] < threshold:
                continue
            candidates = [
                (iou(prediction["box"], box), j)
                for j, box in enumerate(row["boxes"])
                if j not in used
            ]
            overlap, j = max(candidates, default=(0, -1))
            if overlap >= 0.5:
                used.add(j)
                hits.add(j)
        for j, box in enumerate(row["boxes"]):
            if (box[2] - box[0]) * (box[3] - box[1]) < 0.01:
                small.append(j in hits)
    report = {
        "status": "DEVELOPMENT_EVALUATED_NOT_ACCEPTED",
        "date": "2026-10-28",
        "device": "cuda:0",
        "model": detector.metadata,
        "dataset_sha256": DATASET_SHA,
        "samples": 62,
        "independent_acceptance_set": False,
        "historically_reused_development_data": True,
        "upstream_training_overlap_verification": "INCOMPLETE",
        "threshold_selection": "Validation only, frozen five thresholds, one inference pass",
        "selected": selected,
        "threshold_comparison": comparison,
        "detection_confusion_matrix": {
            "tp": selected["tp"],
            "fp": selected["fp"],
            "fn": selected["fn"],
            "tn": None,
            "tn_reason": "Object detection has no finite background-object TN count",
        },
        "small_box_area_definition": "Normalized xyxy area below 0.01, fixed 320px reference",
        "small_boxes": len(small),
        "small_boxes_matched": sum(small),
        "small_box_recall": sum(small) / len(small) if small else None,
        "latencies_seconds": latencies,
        "peak_gpu_allocated_bytes": torch.cuda.max_memory_allocated(),
        "rejected_degenerate_model_boxes": detector.invalid_box_count,
        "test_images_opened": 0,
        "training_updates": 0,
        "experimental_enabled": False,
        "production_accepted": False,
        "predictions": samples,
    }
    Path("ml/reports/sania-phone-development-evaluation-20261028.json").write_text(
        json.dumps(report, indent=2) + "\n", encoding="utf-8"
    )
    print(
        json.dumps(
            {
                k: v
                for k, v in report.items()
                if k not in {"predictions", "latencies_seconds", "threshold_comparison"}
            }
        )
    )


if __name__ == "__main__":
    main()
