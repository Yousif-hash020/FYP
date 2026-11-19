"""CPU feature geometry plus frozen-area diagnostics from saved development predictions."""

import argparse
import json
from pathlib import Path

from phone_training.anchor_geometry import coverage
from phone_training.data import digest
from phone_training.metrics import iou
from phone_training.model_factory import build_detector
from phone_training.validation_diagnostics import diagnose


def small_candidates(dataset, saved):
    # This checks exact validation IDs, pixel-space boxes and saved metrics first.
    diagnose(dataset, saved, image_size=320)
    sources = {r["id"]: r for r in dataset["samples"] if r["split"] == "validation"}
    rows = []
    for row in saved["samples"]:
        source = sources[row["id"]]
        for index, box in enumerate(row["boxes"]):
            area = (
                (box[2] - box[0]) * (box[3] - box[1]) / source["width"] / source["height"] * 320**2
            )
            if area >= 32**2:
                continue
            near = [p for p in row["predictions"] if iou(box, p["box"]) >= 0.5]
            rows.append(
                {
                    "id": row["id"],
                    "box_index": index,
                    "reference_area_at320": area,
                    "best_retained_candidate_iou": max(
                        (iou(box, p["box"]) for p in row["predictions"]), default=0.0
                    ),
                    "maximum_candidate_score_at_iou0_5": max(
                        (p["score"] for p in near), default=None
                    ),
                }
            )
    return {
        "reference_area_definition": "Frozen square320px area<32^2, even for a future512px model",
        "small_ground_truth_boxes": len(rows),
        "with_overlapping_candidate_at_any_retained_score": sum(
            r["maximum_candidate_score_at_iou0_5"] is not None for r in rows
        ),
        "with_overlapping_candidate_at_score0_25": sum(
            (r["maximum_candidate_score_at_iou0_5"] or 0) >= 0.25 for r in rows
        ),
        "with_overlapping_candidate_at_score0_5": sum(
            (r["maximum_candidate_score_at_iou0_5"] or 0) >= 0.5 for r in rows
        ),
        "objects": rows,
        "limit": "Per-truth candidate availability, not one-to-one detection metrics or AP",
        "threshold_tuned": False,
    }


def run(dataset_path, saved_path):
    import torch
    import torchvision

    dataset = json.loads(dataset_path.read_text(encoding="utf-8"))
    saved = json.loads(saved_path.read_text(encoding="utf-8"))
    training = [r for r in dataset["samples"] if r["split"] == "train"]
    if len(training) != 234:
        raise ValueError("Expected the frozen 234-image training cohort")
    candidates = small_candidates(dataset, saved)
    torch.set_num_threads(2)
    profiles = {}
    for size in (320, 512):
        torch.manual_seed(24023)
        model = build_detector(
            {"architecture": "ssdlite320_mobilenet_v3_large", "image_size": size}
        ).eval()
        with torch.inference_mode():
            # Synthetic input verifies the actual transform, backbone and head, not quality.
            images, _ = model.transform([torch.zeros(3, 480, 640)], None)
            features = list(model.backbone(images.tensors).values())
            anchors = model.anchor_generator(images, features)[0]
            head = model.head(features)
            # Uniform rescaling preserves IoU and the original training-area buckets.
            geometry = coverage(training, anchors * (320 / size), image_size=320)
        profiles[str(size)] = {
            "actual_transformed_shape": list(images.tensors.shape),
            "feature_grids": [list(f.shape[-2:]) for f in features],
            "anchor_count": len(anchors),
            "anchor_scales": model.anchor_generator.scales,
            "head_shapes": {k: list(v.shape) for k, v in head.items()},
            "parameter_count": sum(p.numel() for p in model.parameters()),
            "training_box_geometry_in_frozen320_area_buckets": geometry,
        }
    return {
        "status": "CPU_GEOMETRY_AND_SAVED_DEVELOPMENT_EVIDENCE_ONLY",
        "dataset_sha256": digest(dataset_path),
        "saved_predictions_sha256": digest(saved_path),
        "framework": {"torch": torch.__version__, "torchvision": torchvision.__version__},
        "input_profiles": profiles,
        "saved_small_candidate_diagnostics": candidates,
        "new_training_runs": 0,
        "real_image_inference_runs": 0,
        "media_opened": False,
        "pretrained_weights_loaded": False,
        "gpu_used": False,
        "test_access": False,
        "model_acceptance": "NOT_EVALUATED",
        "limitations": [
            "Denser feature grids and larger object pixels do not prove improved detection",
            "Relative anchor scales stay unchanged, so relative size mismatch remains",
            "Saved candidate availability is not one-to-one recall or threshold selection",
            "Evaluation must retain the fixed21small-area objects, not reclassify them at512px",
            "512px costs2.56times input pixels; actual GPU memory/time remain unmeasured",
        ],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", type=Path, required=True)
    parser.add_argument("--validation", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        raise ValueError("Preserve prior resolution evidence")
    report = run(args.dataset, args.validation)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
