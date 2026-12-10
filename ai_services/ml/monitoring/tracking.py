"""Bounded class-aware IoU association; no biometric or global identity claims."""

import math
from dataclasses import dataclass

def iou(left, right):
    """Compute intersection-over-union between two normalized [xmin, ymin, xmax, ymax] boxes."""
    overlap = max(0, min(left[2], right[2]) - max(left[0], right[0])) * max(
        0, min(left[3], right[3]) - max(left[1], right[1])
    )
    area = (left[2] - left[0]) * (left[3] - left[1])
    area += (right[2] - right[0]) * (right[3] - right[1])
    return overlap / (area - overlap) if area > overlap else 0.0


@dataclass
class Track:
    id: int
    label: str
    box: list[float]
    seen: float


class ObjectTracker:
    def __init__(self, *, minimum_iou=0.3, maximum_gap_seconds=1.0, capacity=48):
        if not 0 < minimum_iou <= 1 or not 0 < maximum_gap_seconds <= 5 or not 1 <= capacity <= 48:
            raise ValueError("Invalid tracker limits")
        self.minimum_iou, self.maximum_gap = minimum_iou, maximum_gap_seconds
        self.capacity = capacity
        self.tracks = {}
        self.next_id = 1
        self.last_timestamp = None

    def reset(self):
        self.tracks.clear()
        self.last_timestamp = None

    def update(self, detections, timestamp):
        if not math.isfinite(timestamp) or timestamp < 0 or len(detections) > self.capacity:
            raise ValueError("Invalid tracker input")
        if self.last_timestamp is not None and timestamp <= self.last_timestamp:
            raise ValueError("Tracker requires increasing capture times")
        for d in detections:
            box = d["box"]
            if (
                d["label"] not in {"phone", "person"}
                or len(box) != 4
                or not all(math.isfinite(x) and 0 <= x <= 1 for x in box)
                or box[0] >= box[2]
                or box[1] >= box[3]
            ):
                raise ValueError("Invalid detection geometry")
        self.tracks = {
            k: v for k, v in self.tracks.items() if timestamp - v.seen <= self.maximum_gap
        }
        candidates = sorted(
            (iou(d["box"], t.box), j, k)
            for j, d in enumerate(detections)
            for k, t in self.tracks.items()
            if d["label"] == t.label
        )
        assigned, used = {}, set()
        for score, j, k in reversed(candidates):
            if score >= self.minimum_iou and j not in assigned and k not in used:
                assigned[j] = k
                used.add(k)
        output = []
        for j, d in enumerate(detections):
            track_id = assigned.get(j)
            if track_id is None:
                if self.next_id > 1_000_000:
                    raise ValueError("Session tracking ID capacity exhausted")
                track_id, self.next_id = self.next_id, self.next_id + 1
            self.tracks[track_id] = Track(track_id, d["label"], list(d["box"]), timestamp)
            output.append({**d, "track_id": track_id})
        # Unmatched old tracks may not grow the session beyond its fixed capacity.
        keep = sorted(self.tracks, key=lambda k: (self.tracks[k].seen, k), reverse=True)[
            : self.capacity
        ]
        self.tracks = {k: self.tracks[k] for k in keep}
        self.last_timestamp = timestamp
        return output
