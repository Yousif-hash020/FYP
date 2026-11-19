"""Two scale-aware development fusions from cached predictions, no GPU repeat."""

import json

import cv2
import numpy as np
from audit_small_faces import development, truth_for
from optimization3 import LOCAL, V2, checkpoint, read, save

from neuroproctor_face.accuracy import detection_metrics


def fuse(base, detail, mode):
    def small(row):
        x, y, right, bottom = row["bbox"]
        return min(right - x, bottom - y) < 32

    selected = [r for r in base if mode == "union" or not small(r)]
    selected.extend(r for r in detail if small(r))
    if not selected:
        return []
    boxes = [
        [r["bbox"][0], r["bbox"][1], r["bbox"][2] - r["bbox"][0], r["bbox"][3] - r["bbox"][1]]
        for r in selected
    ]
    keep = np.asarray(
        cv2.dnn.NMSBoxes(boxes, [r["confidence"] for r in selected], 0.05, 0.4, top_k=5000)
    ).reshape(-1)
    return sorted([selected[int(i)] for i in keep], key=lambda r: -r["confidence"])[:512]


def main():
    rows, _ = development()
    base = read(V2 / "face-development-scrfd-960-512-predictions.json")
    detail = read(LOCAL / "face-development-1536-predictions.json")
    results = {}
    for mode in ["union", "switch"]:
        predictions = {r["id"]: fuse(base[r["id"]], detail[r["id"]], mode) for r in rows}
        metrics = {
            str(t): detection_metrics(truth_for(rows), predictions, threshold=t)
            for t in [0.25, 0.3, 0.35, 0.4, 0.45, 0.5]
        }
        best = max(metrics, key=lambda k: metrics[k]["f1"])
        results[mode] = {
            "metrics": metrics,
            "best_threshold": float(best),
            "best_F1": metrics[best]["f1"],
        }
        (LOCAL / f"face-fusion-{mode}-development-predictions.json").write_text(
            json.dumps(predictions), encoding="utf-8"
        )
    save(
        "face-scale-fusion-development.json",
        {
            "profiles": results,
            "weights_reused": True,
            "size_cutoff_original_px": 32,
            "nms_iou": 0.4,
            "final_opened": False,
            "additional_GPU_inference": 0,
            "rationale": (
                "High resolution improves small faces but weakens larger-face recall; "
                "retain960 large detections and use1536 detail only below32 original "
                "pixels"
            ),
        },
    )
    checkpoint(
        {
            "id": "F_SCALE_FUSION",
            "status": "COMPLETE_DEVELOPMENT",
            "best": {
                k: {m: v[m] for m in ["best_F1", "best_threshold"]} for k, v in results.items()
            },
            "evidence": "optimization-pass-03/face-scale-fusion-development.json",
        },
        (
            "Choose one face profile only on development; do not open a new final if "
            "benefit does not justify qualification cost."
        ),
    )
    print(
        {k: {m: v[m] for m in ["best_F1", "best_threshold"]} for k, v in results.items()},
        flush=True,
    )


if __name__ == "__main__":
    main()
