"""Analyze saved validation predictions on CPU; never open media or run a model."""

import argparse
import json
import math
from pathlib import Path

from phone_training.data import digest
from phone_training.metrics import evaluate, iou


def diagnose(dataset, saved, *, image_size):
    if type(image_size) is not int or not 256 <= image_size <= 512:
        raise ValueError("Unsupported diagnostic input size")
    rows = saved["samples"]
    sources = {r["id"]: r for r in dataset["samples"] if r["split"] == "validation"}
    ids = [r["id"] for r in rows]
    if len(ids) != len(set(ids)) or set(ids) != set(sources):
        raise ValueError("Predictions must cover exactly validation, without test or duplicate IDs")
    for row in rows:
        source = sources[row["id"]]
        expected = [
            [v * source["width" if i % 2 == 0 else "height"] for i, v in enumerate(box)]
            for box in source["boxes"]
        ]
        if len(row["boxes"]) != len(expected) or any(
            not math.isclose(a, b, rel_tol=1e-6, abs_tol=1e-3)
            for left, right in zip(row["boxes"], expected, strict=True)
            for a, b in zip(left, right, strict=True)
        ):
            raise ValueError("Saved validation annotations differ from dataset")
    metrics = saved["metrics"]
    score, overlap = metrics["score_threshold"], metrics["iou_threshold"]
    actual = evaluate(rows, score_threshold=score, iou_threshold=overlap)
    for key in ("tp", "fp", "fn", "image_presence_accuracy", "box_f1", "ap50"):
        if actual[key] != metrics[key]:
            raise ValueError("Saved validation metrics do not match predictions")
    confusion = dict.fromkeys(("tp", "tn", "fp", "fn"), 0)
    sizes = {
        name: {"ground_truth_boxes": 0, "matched_boxes": 0} for name in ("small", "medium", "large")
    }
    for row in rows:
        truth = bool(row["boxes"])
        present = any(p["score"] >= score for p in row["predictions"])
        confusion[("tp" if truth else "fp") if present else ("fn" if truth else "tn")] += 1
        matched = set()
        for prediction in sorted(row["predictions"], key=lambda p: -p["score"]):
            if prediction["score"] < score:
                continue
            candidates = [
                (iou(prediction["box"], box), i)
                for i, box in enumerate(row["boxes"])
                if i not in matched
            ]
            best, index = max(candidates, default=(0, -1))
            if best >= overlap:
                matched.add(index)
        source = sources[row["id"]]
        for index, box in enumerate(row["boxes"]):
            area = (
                (box[2] - box[0])
                / source["width"]
                * (box[3] - box[1])
                / source["height"]
                * image_size**2
            )
            bucket = "small" if area < 32**2 else "medium" if area < 96**2 else "large"
            sizes[bucket]["ground_truth_boxes"] += 1
            sizes[bucket]["matched_boxes"] += int(index in matched)
    for counts in sizes.values():
        n = counts["ground_truth_boxes"]
        counts["recall"] = counts["matched_boxes"] / n if n else None
    curves = []
    for threshold in (0.25, 0.5, 0.75, 0.9):
        result = evaluate(rows, score_threshold=threshold, iou_threshold=overlap)
        curves.append(
            {
                k: result[k]
                for k in (
                    "score_threshold",
                    "image_presence_accuracy",
                    "box_precision",
                    "box_recall",
                    "box_f1",
                    "tp",
                    "fp",
                    "fn",
                )
            }
        )
    return {
        "scope": "SAVED_DEVELOPMENT_VALIDATION_ONLY_NOT_INDEPENDENT",
        "model_runs_added": 0,
        "media_opened": False,
        "test_predictions_used": False,
        "selected_epoch": metrics["epoch"],
        "operating_score_threshold_unchanged": score,
        "iou_threshold": overlap,
        "image_presence_confusion": confusion,
        "box_recall_by_resized_area": sizes,
        "area_definition": f"Area after square {image_size}px resize; <32^2, <96^2, >=96^2",
        "area_metric_limit": "Diagnostic recall, NOT COCO small-object AP or area evaluation",
        "threshold_diagnostics": curves,
        "threshold_selected_from_diagnostics": False,
        "model_acceptance": "NOT_EVALUATED",
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", type=Path, required=True)
    parser.add_argument("--validation", type=Path, required=True)
    parser.add_argument("--image-size", type=int, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        raise ValueError("Use a new diagnostic output path; preserve prior evidence")
    result = diagnose(
        json.loads(args.dataset.read_text(encoding="utf-8")),
        json.loads(args.validation.read_text(encoding="utf-8")),
        image_size=args.image_size,
    )
    result.update(dataset_sha256=digest(args.dataset), predictions_sha256=digest(args.validation))
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
