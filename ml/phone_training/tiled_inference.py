"""Bounded crop geometry and pixel-coordinate merging for offline phone inference."""

import math

from phone_training.metrics import iou


def crop_windows(width, height):
    """Four covering windows; approximately 25% overlap relative to tile width."""
    if any(type(v) is not int or v < 8 for v in (width, height)):
        raise ValueError("Expected image dimensions of at least eight pixels")
    # Two tiles of size s with overlap .25*s cover 1.75*s pixels.
    tile_w, tile_h = ((4 * v + 6) // 7 for v in (width, height))
    return [
        (x, y, x + tile_w, y + tile_h) for y in (0, height - tile_h) for x in (0, width - tile_w)
    ]


def remap_predictions(boxes, scores, window):
    """Map model outputs from crop pixels to source pixels; never resize twice."""
    if len(boxes) != len(scores) or len(boxes) > 300:
        raise ValueError("Invalid or excessive crop predictions")
    if len(window) != 4 or any(type(v) is not int or v < 0 for v in window):
        raise ValueError("Expected a nonnegative integer crop window")
    left, top, right, bottom = window
    if right <= left or bottom <= top:
        raise ValueError("Empty crop")
    result = []
    for box, score in zip(boxes, scores, strict=True):
        if (
            len(box) != 4
            or any(type(v) not in (int, float) or not math.isfinite(v) for v in box)
            or type(score) not in (int, float)
            or not math.isfinite(score)
            or not 0 <= score <= 1
            or box[0] >= box[2]
            or box[1] >= box[3]
        ):
            raise ValueError("Invalid model prediction")
        x1, x2 = (min(right, max(left, x + left)) for x in (box[0], box[2]))
        y1, y2 = (min(bottom, max(top, y + top)) for y in (box[1], box[3]))
        if x1 < x2 and y1 < y2:
            result.append({"box": [x1, y1, x2, y2], "score": score})
    return result


def merge_predictions(predictions, *, overlap=0.5, maximum=300):
    """Deterministic score-ordered, single-class NMS over at most five views."""
    if (
        len(predictions) > 1500
        or type(overlap) not in (int, float)
        or not math.isfinite(overlap)
        or not 0 < overlap <= 1
        or type(maximum) is not int
        or not 1 <= maximum <= 300
    ):
        raise ValueError("Invalid merge bounds")
    # Validate before sorting/IoU; do not let malformed candidates affect merging.
    for row in predictions:
        box, score = row["box"], row["score"]
        if (
            len(box) != 4
            or any(type(v) not in (int, float) or not math.isfinite(v) or v < 0 for v in box)
            or not (box[0] < box[2] and box[1] < box[3])
            or type(score) not in (int, float)
            or not math.isfinite(score)
            or not 0 <= score <= 1
        ):
            raise ValueError("Invalid merged candidate")
    kept = []
    for row in sorted(predictions, key=lambda row: -row["score"]):
        if all(iou(row["box"], previous["box"]) <= overlap for previous in kept):
            kept.append(row)
            if len(kept) == maximum:
                break
    return kept
