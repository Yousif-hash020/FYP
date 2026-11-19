"""CPU-only training-label anchor geometry; never model accuracy or acceptance."""

import argparse
import json
from pathlib import Path

from phone_training.data import digest
from phone_training.model_factory import build_detector


def coverage(records, anchors, *, image_size):
    import torch
    from torchvision.ops import box_iou

    if not records or any(row["split"] != "train" for row in records):
        raise ValueError("Anchor selection may inspect training labels only")
    if image_size != 320 or anchors.device.type != "cpu":
        raise ValueError("This geometry experiment is CPU-only at 320px")
    if anchors.ndim != 2 or anchors.shape[1] != 4 or not len(anchors):
        raise ValueError("Invalid anchor tensor")
    if not torch.isfinite(anchors).all() or not (anchors[:, 2:] > anchors[:, :2]).all():
        raise ValueError("Invalid anchor geometry")
    buckets = {name: [] for name in ("small", "medium", "large")}
    for row in records:
        boxes = torch.tensor(row["boxes"], dtype=torch.float32).reshape(-1, 4)
        if not len(boxes):
            continue
        if (
            not torch.isfinite(boxes).all()
            or not ((boxes >= 0) & (boxes <= 1)).all()
            or not (boxes[:, 2:] > boxes[:, :2]).all()
        ):
            raise ValueError("Invalid normalized training box")
        maxima = box_iou(boxes * image_size, anchors).max(dim=1).values.tolist()
        for box, overlap in zip(boxes.tolist(), maxima, strict=True):
            area = (box[2] - box[0]) * (box[3] - box[1]) * image_size**2
            bucket = "small" if area < 32**2 else "medium" if area < 96**2 else "large"
            buckets[bucket].append(overlap)
    return {
        name: {
            "boxes": len(values),
            "mean_best_anchor_iou": sum(values) / len(values) if values else None,
            "best_anchor_iou_at_least_0_25": sum(v >= 0.25 for v in values),
            "best_anchor_iou_at_least_0_5": sum(v >= 0.5 for v in values),
        }
        for name, values in buckets.items()
    }


def run(dataset_path):
    import torch
    import torchvision
    from torchvision.models.detection.image_list import ImageList

    dataset = json.loads(dataset_path.read_text(encoding="utf-8"))
    training = [row for row in dataset["samples"] if row["split"] == "train"]
    if len(training) != 234:
        raise ValueError("Expected the frozen 234-image training cohort")
    torch.set_num_threads(2)
    profiles = {}
    for profile in ("torchvision_default", "small_first_v1"):
        torch.manual_seed(24023)
        model = build_detector(
            {
                "architecture": "ssdlite320_mobilenet_v3_large",
                "image_size": 320,
                "anchor_profile": profile,
            }
        ).eval()
        # An all-zero synthetic tensor supplies feature grid shapes, not detections.
        with torch.inference_mode():
            tensor = torch.zeros(1, 3, 320, 320)
            features = list(model.backbone(tensor).values())
            anchors = model.anchor_generator(ImageList(tensor, [(320, 320)]), features)[0]
            geometry = coverage(training, anchors, image_size=320)
        profiles[profile] = {
            "scales": model.anchor_generator.scales,
            "feature_grids": [list(f.shape[-2:]) for f in features],
            "anchors_per_location": model.anchor_generator.num_anchors_per_location(),
            "anchor_count": len(anchors),
            "parameter_count": sum(p.numel() for p in model.parameters()),
            "training_box_geometry": geometry,
        }
    return {
        "status": "TRAINING_LABEL_GEOMETRY_ONLY",
        "dataset_sha256": digest(dataset_path),
        "training_images": len(training),
        "profiles": profiles,
        "framework": {"torch": torch.__version__, "torchvision": torchvision.__version__},
        "selection_inputs": "Training boxes only; no validation/test labels used for scale choice",
        "media_opened": False,
        "pretrained_weights_loaded": False,
        "gpu_used": False,
        "training_runs": 0,
        "real_image_inference_runs": 0,
        "model_acceptance": "NOT_EVALUATED",
        "limitations": [
            "Anchor overlap is a geometry diagnostic, not detector recall or AP",
            "SSD can regress boxes from poor initial overlap and forces a match per ground truth",
            "Changing the first scale also changes its geometric-mean square anchor",
            "Pretrained head shapes remain compatible, but changed anchor semantics need training",
            "Spatial grid and appearance/domain limitations remain unresolved",
        ],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        raise ValueError("Preserve existing geometry evidence; use a new output path")
    report = run(args.dataset)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
