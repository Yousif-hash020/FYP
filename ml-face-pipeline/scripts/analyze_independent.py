"""Uncertainty/data audits and calibration-excluded summaries, without retuning."""

import hashlib
import json
from collections import Counter, defaultdict

import numpy as np
from bootstrap import ROOT
from PIL import Image

from neuroproctor_face.evaluation import directional_metrics
from neuroproctor_face.geometry import PoseConfig, PoseState

REPORT, LOCAL = ROOT / "reports/independent-v1", ROOT / ".local/independent-v1"


def intervals(metric, truth, groups, seed=20261030):
    false_positive, false_negative = Counter(), Counter()
    for row in metric["failure_cases"]:
        (false_positive if row["kind"] == "FALSE_POSITIVE" else false_negative)[row["image"]] += 1
    cluster = defaultdict(lambda: np.zeros(3))
    for key, target in truth.items():
        fn, fp = false_negative[key], false_positive[key]
        cluster[groups[key]] += [len(target["valid"]) - fn, fp, fn]
    values = np.array(list(cluster.values()))
    rng = np.random.default_rng(seed)
    samples = []
    for _ in range(2000):
        tp, fp, fn = values[rng.integers(0, len(values), len(values))].sum(axis=0)
        p = tp / (tp + fp) if tp + fp else 0
        r = tp / (tp + fn) if tp + fn else 0
        samples.append([p, r, 2 * tp / (2 * tp + fp + fn) if 2 * tp + fp + fn else 0])
    result = np.percentile(samples, [2.5, 97.5], axis=0)
    return {
        "method": "2000 event-cluster bootstrap draws; percentile 95%; not subject-based",
        "seed": seed,
        "event_groups": len(values),
        "precision_95": result[:, 0].tolist(),
        "recall_95": result[:, 1].tolist(),
        "f1_95": result[:, 2].tolist(),
    }


def main():
    face = json.loads((REPORT / "wider-holdout.json").read_text())
    plan = json.loads((REPORT / "wider-selection.json").read_text())
    blocked = set(json.loads((REPORT / "wider-admission.json").read_text())["blocked_ids"])
    choice = face["frozen_choice"]
    metric = face["models"][str(choice["input_size"])]["thresholds"][str(choice["threshold"])]
    truth, controlled, groups = {}, {}, {}
    for row in plan["records"]:
        if row["split"] != "holdout" or row["id"] in blocked:
            continue
        valid = [b for b in row["boxes_xywh_attributes"] if min(b[2:4]) > 0 and not b[7]]
        truth[row["id"]] = {"valid": [[b[0], b[1], b[0] + b[2], b[1] + b[3]] for b in valid]}
        groups[row["id"]] = row["group"]
        if len(valid) == 1 and min(valid[0][2:4]) >= 80 and valid[0][4] <= 1 and valid[0][8] <= 1:
            controlled[row["id"]] = truth[row["id"]]
    summary = {
        "face_all": intervals(metric["all_faces"], truth, groups),
        "face_controlled": intervals(metric["controlled_subset"], controlled, groups),
        "head": {},
        "dataset_integrity": {},
    }
    head_choice = json.loads((REPORT / "head-threshold-choice.json").read_text())["configuration"]
    classifier = PoseState(PoseConfig(**head_choice))
    classes = ["FORWARD", "LEFT", "RIGHT", "UP", "DOWN", "TILTED", "UNKNOWN"]
    for split in ["development", "holdout"]:
        data = json.loads((REPORT / f"head-{split}.json").read_text())
        rows = [
            r for r in data["records"] if r["pan_right_degrees"] != 0 or r["tilt_up_degrees"] != 0
        ]
        truth = [r["reference_direction"] for r in rows]
        baseline = directional_metrics(truth, [r["direction"] for r in rows], classes)
        calibrated = directional_metrics(
            truth, [classifier.direction(r["relative_angles"]) for r in rows], classes
        )
        available = [r for r in rows if r["relative_angles"] is not None]
        errors = [
            [
                abs(r["relative_angles"][0] + r["tilt_up_degrees"]),
                abs(r["relative_angles"][1] - r["pan_right_degrees"]),
            ]
            for r in available
        ]
        summary["head"][split] = {
            "primary_probe_samples": len(rows),
            "neutral_reference_images_excluded": len(data["records"]) - len(rows),
            "reason": (
                "Calibration images cannot also count as independent probe su"
                "ccesses; aggregate rows retained in raw report for transpare"
                "ncy"
            ),
            "baseline": baseline,
            "development_calibrated_thresholds": head_choice,
            "calibrated": calibrated,
            "pitch_yaw_MAE_available_nominal_targets_only": np.mean(errors, axis=0).tolist(),
            "angle_error_samples": len(errors),
            "roll_ground_truth": False,
            "test_retuning": False,
        }
    # Audit duplicates and corruption; dHash similarity does not prove identity.
    for dataset, manifest, file_manifest, path_key in [
        ("pointing04", "pointing04-selection.json", None, "relative_path"),
        ("mpiiface", "mpiiface-selection.json", "mpiiface-files.json", "path"),
    ]:
        plan = json.loads((REPORT / manifest).read_text())
        files = (
            None
            if file_manifest is None
            else {r["id"]: r for r in json.loads((REPORT / file_manifest).read_text())}
        )
        subjects = defaultdict(set)
        sha_seen = {}
        pixel_seen = {}
        duplicates = []
        dimensions = Counter()
        for row in plan["records"]:
            info = row if files is None else files[row["id"]]
            path = LOCAL / info[path_key]
            content = path.read_bytes()
            if hashlib.sha256(content).hexdigest() != info["sha256"]:
                raise ValueError("Image changed after admission")
            with Image.open(path) as image:
                image.verify()
            with Image.open(path) as image:
                rgb = np.asarray(image.convert("RGB"))
                dimensions[f"{image.width}x{image.height}"] += 1
            digest = hashlib.sha256(rgb.tobytes()).hexdigest()
            for value, seen in [(info["sha256"], sha_seen), (digest, pixel_seen)]:
                if value in seen and seen[value][1] != row["split"]:
                    duplicates.append([seen[value][0], row["id"]])
                seen[value] = (row["id"], row["split"])
            subjects[row["split"]].add(row["subject"])
        shared = subjects["development"] & subjects["holdout"]
        summary["dataset_integrity"][dataset] = {
            "images_verified": len(plan["records"]),
            "corrupt_images": 0,
            "cross_split_exact_or_pixel_duplicates": duplicates,
            "shared_subject_ids": sorted(shared),
            "dimensions": dict(dimensions),
            "near_duplicate_review": (
                "WIDER dHash screening is reported separately; subject IDs go"
                "vern these controlled datasets"
            ),
            "pretrained_historical_training_overlap_exhaustively_proven_absent": False,
        }
        if shared or duplicates:
            raise ValueError("Independent split leakage detected; qualification blocked")
    (REPORT / "analysis.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print(
        json.dumps(
            {
                "face_controlled_CI": summary["face_controlled"],
                "head_primary_holdout_macro_f1": summary["head"]["holdout"]["calibrated"][
                    "macro_f1_supported_classes"
                ],
            }
        ),
        flush=True,
    )


if __name__ == "__main__":
    main()
