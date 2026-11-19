"""Ground-truth evaluation utilities; unavailable predictions remain failures."""

import numpy as np


def box_iou(box, others):
    box = np.asarray(box, float)
    others = np.asarray(others, float).reshape(-1, 4)
    if box.shape != (4,) or not np.isfinite(box).all() or not np.isfinite(others).all():
        raise ValueError("Finite xyxy boxes required")
    if (box[2:] <= box[:2]).any() or (others[:, 2:] <= others[:, :2]).any():
        raise ValueError("Positive box extents required")
    overlap = np.maximum(0, np.minimum(box[2:], others[:, 2:]) - np.maximum(box[:2], others[:, :2]))
    intersection = overlap.prod(axis=1)
    return intersection / (
        (box[2:] - box[:2]).prod() + (others[:, 2:] - others[:, :2]).prod(axis=1) - intersection
    )


def detection_metrics(truth, predictions, *, threshold=0.7, iou=0.5):
    if not truth or not 0 <= threshold <= 1 or not 0 < iou <= 1:
        raise ValueError("Nonempty ground truth and valid thresholds required")
    if set(predictions) != set(truth):
        raise ValueError("Every evaluated image requires an explicit prediction list")
    matched = {key: set() for key in truth}
    ground_truth = sum(len(row["valid"]) for row in truth.values())
    if not ground_truth:
        raise ValueError("No valid annotated faces")
    ranked = []
    for key, values in predictions.items():
        for value in values:
            score = float(value["confidence"])
            if not np.isfinite(score) or not 0 <= score <= 1:
                raise ValueError("Bounded model detection scores required")
            ranked.append((score, key, value["bbox"]))
    ranked.sort(key=lambda row: -row[0])
    curve, size_matches, failures = [], [], []
    for score, key, box in ranked:
        valid, ignored = truth[key]["valid"], truth[key].get("ignore", [])
        overlaps = box_iou(box, valid)
        eligible = [
            index
            for index, value in enumerate(overlaps)
            if value >= iou and index not in matched[key]
        ]
        if eligible:
            chosen = max(eligible, key=lambda index: overlaps[index])
            matched[key].add(chosen)
            curve.append((score, 1, 0))
            size_matches.append((key, chosen, score))
        elif ignored and np.max(box_iou(box, ignored), initial=0) >= iou:
            continue
        else:
            curve.append((score, 0, 1))
            if score >= threshold:
                failures.append(
                    {"image": key, "kind": "FALSE_POSITIVE", "box": box, "score": score}
                )
    tp = sum(hit for score, hit, _ in curve if score >= threshold)
    fp = sum(miss for score, _, miss in curve if score >= threshold)
    fn = ground_truth - tp
    precision = tp / (tp + fp) if tp + fp else 0.0
    recall = tp / ground_truth
    by_size = {}
    for name, low, high in (("small", 0, 32), ("medium", 32, 96), ("large", 96, float("inf"))):
        targets = {
            (key, index)
            for key, row in truth.items()
            for index, b in enumerate(row["valid"])
            if low <= min(b[2] - b[0], b[3] - b[1]) < high
        }
        hits = sum(
            (key, index) in targets and score >= threshold for key, index, score in size_matches
        )
        by_size[name] = {
            "ground_truth": len(targets),
            "true_positives": hits,
            "recall": hits / len(targets) if targets else None,
        }
    cumulative_tp = np.cumsum([row[1] for row in curve])
    cumulative_fp = np.cumsum([row[2] for row in curve])
    recalls = cumulative_tp / ground_truth
    precisions = cumulative_tp / np.maximum(1, cumulative_tp + cumulative_fp)
    # VOC-style all-point interpolated AP at IoU .5, not official WIDER easy/medium/hard AP.
    r = np.r_[0.0, recalls, 1.0]
    p = np.r_[0.0, precisions, 0.0]
    for index in range(len(p) - 2, -1, -1):
        p[index] = max(p[index], p[index + 1])
    changed = np.flatnonzero(r[1:] != r[:-1])
    ap = float(np.sum((r[changed + 1] - r[changed]) * p[changed + 1]))
    detected_at_threshold = {
        (key, index) for key, index, score in size_matches if score >= threshold
    }
    for key, row in truth.items():
        failures.extend(
            {"image": key, "kind": "FALSE_NEGATIVE", "box": box}
            for index, box in enumerate(row["valid"])
            if (key, index) not in detected_at_threshold
        )
    return {
        "images": len(truth),
        "annotated_faces": ground_truth,
        "score_threshold": threshold,
        "iou_threshold": iou,
        "precision": precision,
        "recall": recall,
        "f1": 2 * precision * recall / (precision + recall) if precision + recall else 0.0,
        "true_positives": tp,
        "false_positives": fp,
        "false_negatives": fn,
        "AP50_voc_all_point": ap,
        "recall_by_minimum_face_dimension_pixels": by_size,
        "failure_cases": failures,
    }


def landmark_metrics(
    reference, predictions, *, failure_threshold=0.1, normalization="outer_corners"
):
    if len(reference) != len(predictions) or not reference or not 0 < failure_threshold < 1:
        raise ValueError("Aligned nonempty landmark sets required")
    errors = []
    unavailable = 0
    for target, observed in zip(reference, predictions, strict=True):
        target = np.asarray(target, float)
        if target.shape != (68, 2) or not np.isfinite(target).all():
            raise ValueError("68 native annotated coordinates required")
        if normalization == "outer_corners":
            normalizer = np.linalg.norm(target[36] - target[45])
        elif normalization == "eye_centers":
            normalizer = np.linalg.norm(target[36:42].mean(axis=0) - target[42:48].mean(axis=0))
        else:
            raise ValueError("Declare outer_corners or eye_centers normalization")
        if normalizer <= 1e-8:
            raise ValueError("Degenerate annotated interocular distance")
        if observed is None:
            errors.append(float("inf"))
            unavailable += 1
            continue
        observed = np.asarray(observed, float)
        if observed.shape != target.shape or not np.isfinite(observed).all():
            raise ValueError("Invalid predicted landmarks")
        errors.append(float(np.linalg.norm(observed - target, axis=1).mean() / normalizer))
    finite = [value for value in errors if np.isfinite(value)]
    return {
        "samples": len(errors),
        "available": len(finite),
        "unavailable": unavailable,
        "normalization": normalization,
        "NME_available_only": float(np.mean(finite)) if finite else None,
        "failure_threshold": failure_threshold,
        "failure_rate_including_unavailable": sum(v > failure_threshold for v in errors)
        / len(errors),
        "per_sample_nme": [value if np.isfinite(value) else None for value in errors],
    }
