"""Independent ground-truth face evaluation with development-only selection."""

import argparse
import hashlib
import json
import time
from collections import Counter

import cv2
import numpy as np
import torch
from bootstrap import ROOT
from evaluate import Monitor, stats
from PIL import Image

from neuroproctor_face.accuracy import detection_metrics
from neuroproctor_face.detection import YuNetDetector

LOCAL = ROOT / ".local/independent-v1"
REPORT = ROOT / "reports/independent-v1"


def save(name, value):
    (REPORT / name).write_text(json.dumps(value, indent=2) + "\n", encoding="utf-8")


def audited_wider():
    plan_path = REPORT / "wider-selection.json"
    plan = json.loads(plan_path.read_text())
    files = {row["id"]: row for row in json.loads((REPORT / "wider-files.json").read_text())}
    seen, pixels, near, blocked = {}, {}, [], set()
    issues = []
    for row in plan["records"]:
        file = files[row["id"]]
        path = LOCAL / file["relative_path"]
        if not path.resolve().is_relative_to(LOCAL.resolve()):
            raise ValueError("Dataset image escapes owned storage")
        if hashlib.sha256(path.read_bytes()).hexdigest() != file["sha256"]:
            raise ValueError("Independent image hash changed")
        with Image.open(path) as image:
            if image.width * image.height > 24_000_000:
                raise ValueError("Image exceeds pixel bound")
            image.verify()
        with Image.open(path) as image:
            rgb = np.asarray(image.convert("RGB"))
        digest = hashlib.sha256(rgb.tobytes()).hexdigest()
        tiny = cv2.resize(cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY), (9, 8))
        bits = (tiny[:, 1:] > tiny[:, :-1]).ravel()
        for prior_id, split, prior_bits in near:
            if split != row["split"] and np.count_nonzero(bits != prior_bits) <= 3:
                blocked.update((prior_id, row["id"]))
                issues.append(
                    {"kind": "NEAR_DUPLICATE_ACROSS_SPLITS", "ids": [prior_id, row["id"]]}
                )
        if file["sha256"] in seen or digest in pixels:
            other = seen.get(file["sha256"], pixels.get(digest))
            blocked.update((other, row["id"]))
            issues.append({"kind": "EXACT_OR_PIXEL_DUPLICATE", "ids": [other, row["id"]]})
        seen[file["sha256"]] = pixels[digest] = row["id"]
        near.append((row["id"], row["split"], bits))
    admission = {
        "frozen_selection_sha256": hashlib.sha256(plan_path.read_bytes()).hexdigest(),
        "images_verified": len(files),
        "blocked_ids": sorted(blocked),
        "issues": issues,
        "protocol": (
            "Before predictions: exclude both members of exact/pixel dupl"
            "icate or cross-split dHash distance <=3; no model-based filt"
            "ering"
        ),
        "subject_disjoint_proven": False,
        "event_groups_disjoint": True,
    }
    prior = REPORT / "wider-admission.json"
    if prior.exists() and json.loads(prior.read_text()) != admission:
        raise ValueError("Frozen data admission changed")
    save("wider-admission.json", admission)
    return plan, files, blocked


def main(split):
    output = REPORT / f"wider-{split}.json"
    if output.exists():
        raise ValueError("Do not overwrite independent evaluation evidence")
    torch.set_num_threads(2)
    cv2.setNumThreads(2)
    if not torch.cuda.is_available() or torch.cuda.mem_get_info()[0] < 512 * 1024**2:
        raise RuntimeError("GPU busy/unavailable; do not disrupt other workloads")
    torch.cuda.set_per_process_memory_fraction(0.25)
    torch.backends.cudnn.allow_tf32 = False
    torch.backends.cuda.matmul.allow_tf32 = False
    plan, files, blocked = audited_wider()
    rows = [row for row in plan["records"] if row["split"] == split and row["id"] not in blocked]
    choice = REPORT / "face-choice.json"
    if split == "holdout":
        frozen_choice = json.loads(choice.read_text())
        sizes = sorted({320, frozen_choice["input_size"]})
    else:
        if (REPORT / "wider-holdout.json").exists():
            raise ValueError("Cannot tune after opening the holdout")
        sizes = [320, 640]
    truth, controlled = {}, {}
    for row in rows:
        valid, ignored, attributes = [], [], []
        for box in row["boxes_xywh_attributes"]:
            x, y, w, h = box[:4]
            if min(w, h) <= 0:
                continue
            target = [x, y, x + w, y + h]
            if box[7]:
                ignored.append(target)
            else:
                valid.append(target)
                attributes.append(box)
        truth[row["id"]] = {"valid": valid, "ignore": ignored}
        if (
            len(valid) == 1
            and min(attributes[0][2:4]) >= 80
            and attributes[0][4] <= 1
            and attributes[0][8] <= 1
        ):
            controlled[row["id"]] = truth[row["id"]]
    monitor = Monitor()
    report = {
        "split": split,
        "frozen_selection_sha256": hashlib.sha256(
            (REPORT / "wider-selection.json").read_bytes()
        ).hexdigest(),
        "images": len(rows),
        "ground_truth": "PUBLISHER_HUMAN_BOXES",
        "models": {},
        "AP_limitation": (
            "VOC-style AP50 from score>=.05 and max32 output boxes per im"
            "age, not official WIDER easy/medium/hard AP"
        ),
        "training_performed": False,
        "production_accepted": False,
    }
    options = []
    started = time.perf_counter()
    for size in sizes:
        torch.cuda.reset_peak_memory_stats()
        detector = YuNetDetector(
            ROOT / ".local/yunet.onnx", input_size=size, threshold=0.05, compiled=True
        )
        predictions, latency, errors = {}, [], []
        for row in rows:
            image = cv2.imread(str(LOCAL / files[row["id"]]["relative_path"]))
            if image is None:
                raise ValueError("Previously verified image failed decode")
            rgb = cv2.cvtColor(image, cv2.COLOR_BGR2RGB)
            tick = time.perf_counter()
            try:
                predictions[row["id"]] = detector.detect(rgb)
            except (ValueError, RuntimeError, cv2.error) as error:
                predictions[row["id"]] = []
                errors.append({"id": row["id"], "error_type": type(error).__name__})
            latency.append((time.perf_counter() - tick) * 1000)
        thresholds = (
            [0.3, 0.5, 0.7] if split == "development" else sorted({0.7, frozen_choice["threshold"]})
        )
        variants = {}
        for threshold in thresholds:
            metric = detection_metrics(truth, predictions, threshold=threshold)
            control_metric = (
                detection_metrics(
                    controlled, {key: predictions[key] for key in controlled}, threshold=threshold
                )
                if controlled
                else None
            )
            variants[str(threshold)] = {"all_faces": metric, "controlled_subset": control_metric}
            options.append(
                {"input_size": size, "threshold": threshold, "development_f1": metric["f1"]}
            )
        report["models"][str(size)] = {
            "thresholds": variants,
            "latency": stats(latency),
            "actual_device": detector.device,
            "cuda_fallbacks": detector.fallbacks,
            "peak_torch_allocated_bytes": torch.cuda.max_memory_allocated(),
            "input_errors_counted_as_misses": errors,
            "processed_count": len(predictions),
        }
        (LOCAL / f"wider-{split}-{size}-predictions.json").write_text(
            json.dumps(predictions), encoding="utf-8"
        )
        detector.close()
        print(
            json.dumps(
                {
                    "split": split,
                    "size": size,
                    "images": len(rows),
                    "f1_at_07": variants["0.7"]["all_faces"]["f1"],
                }
            ),
            flush=True,
        )
    report["resources"] = monitor.close()
    report["elapsed_seconds"] = time.perf_counter() - started
    report["annotation_class_counts"] = dict(
        Counter(len(truth[row["id"]]["valid"]) for row in rows)
    )
    if split == "development":
        chosen = max(
            options,
            key=lambda option: (
                option["development_f1"],
                -option["input_size"],
                option["threshold"],
            ),
        )
        chosen.update(
            selection="Maximum all-valid-face development F1; no holdout inference before freezing",
            development_report="wider-development.json",
            selection_sha256=report["frozen_selection_sha256"],
            runtime_maximum_detections=32,
        )
        save("face-choice.json", chosen)
    else:
        report["frozen_choice"] = frozen_choice
        chosen_metric = report["models"][str(frozen_choice["input_size"])]["thresholds"][
            str(frozen_choice["threshold"])
        ]["all_faces"]
        report["meets_f1_080_on_all_faces"] = chosen_metric["f1"] >= 0.8
    save(output.name, report)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--split", choices=["development", "holdout"], required=True)
    main(parser.parse_args().split)
