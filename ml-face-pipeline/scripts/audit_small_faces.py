"""Attribute cached development misses without reading any new final images."""

from collections import Counter, defaultdict

import cv2
import numpy as np
from optimization3 import LOCAL, ROOT, V2, read, save

from neuroproctor_face.accuracy import detection_metrics


def development():
    rows = [
        r
        for r in read(ROOT / "reports/independent-v2/wider-selection.json")["records"]
        if r["split"] == "development"
    ]
    files = {r["id"]: r for r in read(ROOT / "reports/independent-v2/wider-files.json")}
    return rows, files


def truth_for(rows):
    truth = {}
    for row in rows:
        valid, ignored = [], []
        for b in row["boxes_xywh_attributes"]:
            x, y, w, h = b[:4]
            if min(w, h) > 0:
                (ignored if b[7] else valid).append([x, y, x + w, y + h])
        truth[row["id"]] = {"valid": valid, "ignore": ignored}
    return truth


def main():
    rows, files = development()
    predictions = read(V2 / "face-development-scrfd-960-512-predictions.json")
    metrics = detection_metrics(truth_for(rows), predictions, threshold=0.35)
    missing = {
        (r["image"], tuple(r["box"]))
        for r in metrics["failure_cases"]
        if r["kind"] == "FALSE_NEGATIVE"
    }
    sizes, subgroup = [], defaultdict(lambda: Counter())
    crops = []
    clipped, under_four, maximum_gt = 0, 0, 0
    for row in rows:
        bgr = cv2.imread(str(V2 / files[row["id"]]["path"]))
        h, w = bgr.shape[:2]
        scale = min(960 / h, 960 / w)
        valid = [b for b in row["boxes_xywh_attributes"] if min(b[2:4]) > 0 and not b[7]]
        maximum_gt = max(maximum_gt, len(valid))
        for b in valid:
            x, y, bw, bh = b[:4]
            missed = (row["id"], (x, y, x + bw, y + bh)) in missing
            size = min(bw, bh)
            sizes.append(size)
            under_four += size < 4
            clipped += x < 0 or y < 0 or x + bw > w or y + bh > h
            for name, value in [
                ("blur", b[4]),
                ("occlusion", b[8]),
                ("pose", b[9]),
                ("input_pixel_bin", str(np.searchsorted([4, 8, 16, 32], size * scale))),
            ]:
                subgroup[(name, str(value))]["GT"] += 1
                subgroup[(name, str(value))]["misses"] += missed
            if missed and size < 32 and len(crops) < 24:
                pad = max(4, round(max(bw, bh) * 0.5))
                crop = bgr[
                    max(0, y - pad) : min(h, y + bh + pad), max(0, x - pad) : min(w, x + bw + pad)
                ]
                if crop.size:
                    view = cv2.resize(crop, (120, 100), interpolation=cv2.INTER_NEAREST)
                    cv2.putText(
                        view, f"{bw}x{bh} blur{b[4]} occ{b[8]}", (2, 12), 0, 0.3, (0, 255, 255), 1
                    )
                    crops.append(view)
    while len(crops) < 24:
        crops.append(np.zeros((100, 120, 3), np.uint8))
    cv2.imwrite(
        str(LOCAL / "small-development-misses.jpg"),
        np.vstack([np.hstack(crops[i : i + 6]) for i in range(0, 24, 6)]),
    )
    result = {
        "images": len(rows),
        "baseline_fixed_threshold": 0.35,
        "baseline_metrics": metrics,
        "GT_min_dimension_quantiles": np.quantile(sizes, [0, 0.1, 0.25, 0.5, 0.75, 1]).tolist(),
        "GT_under_original4px": int(under_four),
        "GT_extending_outside_image": int(clipped),
        "max_valid_GT_faces_per_image": maximum_gt,
        "output_cap": 512,
        "subgroups": [
            {
                "attribute": name,
                "value": value,
                **counts,
                "recall": 1 - counts["misses"] / counts["GT"],
            }
            for (name, value), counts in subgroup.items()
        ],
        "matching_audit": (
            "Positive xywh converted to xyxy once; invalid flag index7 goes to "
            "ignored truth; IoU.5, confidence-ranked one-to-one matching; no removed "
            "hard cases"
        ),
        "resize_audit": (
            "Aspect-preserving top-left padding, scale=min(S/h,S/w), two anchors per "
            "stride; checked independent CPU/CUDA graph parity in existing tests. New "
            "sizes require their own parity tests."
        ),
        "hypothesis": (
            "At960 many small faces occupy<16 model pixels;1280/1536 are1.33x/1.6x "
            "linear scales. Test gain versus VRAM/latency, not unlimited upscaling."
        ),
    }
    save("small-face-development-audit.json", result)
    print(
        {
            "development_F1": metrics["f1"],
            "size_quantiles": result["GT_min_dimension_quantiles"],
            "under4px": int(under_four),
            "max_faces": maximum_gt,
        },
        flush=True,
    )


if __name__ == "__main__":
    main()
