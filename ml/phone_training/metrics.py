"""Single-class detection metrics, explicit image vs box semantics.

AP is an independently implemented 101-point interpolated metric over all supplied
detections, not claimed equivalent to the full COCO evaluator's area/crowd rules.
"""

import math


def iou(left, right):
    overlap = max(0, min(left[2], right[2]) - max(left[0], right[0])) * max(
        0, min(left[3], right[3]) - max(left[1], right[1])
    )
    area = (left[2] - left[0]) * (left[3] - left[1])
    area += (right[2] - right[0]) * (right[3] - right[1])
    return overlap / (area - overlap) if area > overlap else 0.0


def matching(samples, threshold):
    predictions = sorted(
        (
            (float(p["score"]), i, p["box"])
            for i, row in enumerate(samples)
            for p in row["predictions"]
        ),
        key=lambda x: (-x[0], x[1]),
    )
    matched = [set() for _ in samples]
    outcomes = []
    for score, index, box in predictions:
        candidates = [
            (iou(box, truth), j)
            for j, truth in enumerate(samples[index]["boxes"])
            if j not in matched[index]
        ]
        best, truth_index = max(candidates, default=(0.0, -1))
        hit = best >= threshold
        if hit:
            matched[index].add(truth_index)
        outcomes.append((score, int(hit), index))
    return outcomes


def average_precision(outcomes, positives):
    if not positives:
        return None
    tp = 0
    curve = []
    for rank, (_, hit, _) in enumerate(outcomes, 1):
        tp += hit
        curve.append((tp / positives, tp / rank))
    return (
        sum(max((p for r, p in curve if r >= recall / 100), default=0.0) for recall in range(101))
        / 101
    )


def evaluate(samples, *, score_threshold=0.5, iou_threshold=0.5):
    if not samples or not 0 <= score_threshold <= 1 or not 0 < iou_threshold <= 1:
        raise ValueError("Invalid evaluation bounds")
    for row in samples:
        for box in row["boxes"] + [p["box"] for p in row["predictions"]]:
            if len(box) != 4 or any(not math.isfinite(v) for v in box):
                raise ValueError("Invalid box")
            if box[0] >= box[2] or box[1] >= box[3]:
                raise ValueError("Degenerate box")
        if any(
            not math.isfinite(p["score"]) or not 0 <= p["score"] <= 1 for p in row["predictions"]
        ):
            raise ValueError("Invalid detection score")
    positives = sum(len(r["boxes"]) for r in samples)
    outcomes = matching(samples, iou_threshold)
    thresholded = [
        (score, hit, index) for score, hit, index in outcomes if score >= score_threshold
    ]
    tp = sum(hit for _, hit, _ in thresholded)
    fp = len(thresholded) - tp
    fn = positives - tp
    precision = tp / (tp + fp) if tp + fp else 0.0
    recall = tp / positives if positives else None
    f1 = 2 * tp / (2 * tp + fp + fn) if 2 * tp + fp + fn else None
    aps = {
        f"{threshold / 100:.2f}": average_precision(matching(samples, threshold / 100), positives)
        for threshold in range(50, 100, 5)
    }
    accuracy = sum(
        bool(r["boxes"]) == any(p["score"] >= score_threshold for p in r["predictions"])
        for r in samples
    ) / len(samples)
    return {
        "samples": len(samples),
        "ground_truth_boxes": positives,
        "image_presence_accuracy": accuracy,
        "box_precision": precision,
        "box_recall": recall,
        "box_f1": f1,
        "tp": tp,
        "fp": fp,
        "fn": fn,
        "ap50": aps["0.50"],
        "ap75": aps["0.75"],
        "map50_95": sum(aps.values()) / 10 if positives else None,
        "small_object_ap": None,
        "small_object_ap_status": "COCO_AREA_EVALUATOR_PENDING",
        "score_threshold": score_threshold,
        "iou_threshold": iou_threshold,
        "ap_method": "101_POINT_SINGLE_CLASS_NO_CROWD_AREA_RULES",
        "independent_evaluation": False,
        "model_acceptance": "NOT_EVALUATED",
    }
