"""
NeuroProctor AI — Multi-Frame Face & Identity Tracker.
Tracks examinee and secondary face detections across video frames.
Provides track persistence, centroid & IoU matching, occlusion handling,
and identity smoothing to prevent jitter in exam proctoring.
"""

from dataclasses import dataclass, field
from typing import List, Tuple, Optional, Dict
import numpy as np
import time

from .face_detection import FaceDetection


@dataclass
class TrackedFace:
    """Represents a continuous facial track across frames."""
    track_id: int
    bbox: Tuple[float, float, float, float]
    landmarks: np.ndarray
    score: float
    student_id: Optional[str] = None
    similarity_history: List[float] = field(default_factory=list)
    verified: bool = False
    is_primary: bool = False
    frames_active: int = 1
    frames_missed: int = 0
    last_seen_timestamp_ms: float = 0.0
    status: str = "ACTIVE"   # "ACTIVE", "OCCLUDED", "LOST"

    @property
    def smoothed_similarity(self) -> float:
        if not self.similarity_history:
            return 0.0
        return float(np.median(self.similarity_history[-10:]))


class MultiFrameFaceTracker:
    """
    Associates face detections across frames using spatial centroid distance
    and Bounding Box Intersection-over-Union (IoU).
    """

    def __init__(
        self,
        max_missed_frames: int = 15,          # Fallback frame count when timestamps absent
        max_occlusion_frames: int = 60,       # Fallback frame count for writing head-down occlusion
        max_missed_seconds: float = 1.0,      # Real-time elapsed threshold before dropping track
        max_occlusion_seconds: float = 2.5,   # Real-time grace period for writing posture occlusion
        iou_threshold: float = 0.25,
        max_distance_norm: float = 0.20,       # 20% of image diagonal
    ):
        self.max_missed_frames = max_missed_frames
        self.max_occlusion_frames = max_occlusion_frames
        self.max_missed_seconds = max_missed_seconds
        self.max_occlusion_seconds = max_occlusion_seconds
        self.iou_threshold = iou_threshold
        self.max_distance_norm = max_distance_norm

        self.next_track_id: int = 1
        self.tracks: Dict[int, TrackedFace] = {}
        self.primary_track_id: Optional[int] = None

    def _compute_iou(self, b1: Tuple[float, float, float, float], b2: Tuple[float, float, float, float]) -> float:
        xA = max(b1[0], b2[0])
        yA = max(b1[1], b2[1])
        xB = min(b1[2], b2[2])
        yB = min(b1[3], b2[3])

        inter = max(0.0, xB - xA) * max(0.0, yB - yA)
        area1 = (b1[2] - b1[0]) * (b1[3] - b1[1])
        area2 = (b2[2] - b2[0]) * (b2[3] - b2[1])
        union = area1 + area2 - inter
        if union <= 0.0:
            return 0.0
        return float(inter / union)

    def _compute_center_dist(
        self,
        b1: Tuple[float, float, float, float],
        b2: Tuple[float, float, float, float],
        diag: float
    ) -> float:
        c1x, c1y = (b1[0] + b1[2]) / 2.0, (b1[1] + b1[3]) / 2.0
        c2x, c2y = (b2[0] + b2[2]) / 2.0, (b2[1] + b2[3]) / 2.0
        dist = np.sqrt((c1x - c2x) ** 2 + (c1y - c2y) ** 2)
        return float(dist / max(1.0, diag))

    def update(
        self,
        detections: List[FaceDetection],
        frame_shape: Tuple[int, int],
        timestamp_ms: Optional[float] = None,
        is_writing_posture: bool = False,
    ) -> List[TrackedFace]:
        """
        Updates tracking state with current frame face detections.
        Handles temporary occlusions gracefully during writing posture.
        """
        now_ms = timestamp_ms if timestamp_ms is not None else time.time() * 1000.0
        h, w = frame_shape[:2]
        diag = np.sqrt(w * w + h * h)

        matched_tracks = set()
        matched_dets = set()

        # Step 1: Match existing active tracks to new detections via IoU & Distance
        track_ids = list(self.tracks.keys())
        for t_id in track_ids:
            track = self.tracks[t_id]
            best_iou = 0.0
            best_det_idx = -1

            for d_idx, det in enumerate(detections):
                if d_idx in matched_dets:
                    continue
                iou = self._compute_iou(track.bbox, det.bbox)
                dist_norm = self._compute_center_dist(track.bbox, det.bbox, diag)

                # Match if good IoU OR nearby centroid
                if iou >= self.iou_threshold or (dist_norm <= self.max_distance_norm and iou > 0.05):
                    if iou > best_iou:
                        best_iou = iou
                        best_det_idx = d_idx

            if best_det_idx >= 0:
                det = detections[best_det_idx]
                track.bbox = det.bbox
                track.landmarks = det.landmarks
                track.score = det.score
                track.frames_active += 1
                track.frames_missed = 0
                track.last_seen_timestamp_ms = now_ms
                track.status = "ACTIVE"
                matched_tracks.add(t_id)
                matched_dets.add(best_det_idx)

        # Step 2: Handle unmatched tracks (missed detections)
        allowed_missed_frames = self.max_occlusion_frames if is_writing_posture else self.max_missed_frames
        allowed_missed_seconds = self.max_occlusion_seconds if is_writing_posture else self.max_missed_seconds
        dead_tracks = []
        for t_id, track in self.tracks.items():
            if t_id not in matched_tracks:
                track.frames_missed += 1
                has_valid_time = (track.last_seen_timestamp_ms > 0.0 and now_ms >= track.last_seen_timestamp_ms)
                elapsed_s = (now_ms - track.last_seen_timestamp_ms) / 1000.0 if has_valid_time else 0.0

                # Check occlusion grace period: prioritize elapsed seconds if timestamps valid, else frame count
                if is_writing_posture:
                    is_occluded = (elapsed_s <= allowed_missed_seconds) if has_valid_time else (track.frames_missed <= allowed_missed_frames)
                    track.status = "OCCLUDED" if is_occluded else "LOST"
                else:
                    track.status = "LOST"

                # Drop dead tracks exceeding grace limits
                is_dead = (elapsed_s > allowed_missed_seconds) if has_valid_time else (track.frames_missed > allowed_missed_frames)
                if is_dead:
                    dead_tracks.append(t_id)

        for d_id in dead_tracks:
            del self.tracks[d_id]
            if self.primary_track_id == d_id:
                self.primary_track_id = None

        # Step 3: Spawn new tracks for unmatched detections
        for d_idx, det in enumerate(detections):
            if d_idx not in matched_dets:
                t_id = self.next_track_id
                self.next_track_id += 1
                new_track = TrackedFace(
                    track_id=t_id,
                    bbox=det.bbox,
                    landmarks=det.landmarks,
                    score=det.score,
                    is_primary=det.is_primary,
                    frames_active=1,
                    frames_missed=0,
                    last_seen_timestamp_ms=now_ms,
                    status="ACTIVE",
                )
                self.tracks[t_id] = new_track

        # Step 4: Designate primary examinee track
        if self.tracks:
            # Pick track with most active frames and closest to center
            if self.primary_track_id not in self.tracks or self.tracks[self.primary_track_id].status != "ACTIVE":
                active_tracks = [t for t in self.tracks.values() if t.status == "ACTIVE"]
                if active_tracks:
                    # Sort by area * score
                    def score_fn(t: TrackedFace) -> float:
                        bw = t.bbox[2] - t.bbox[0]
                        bh = t.bbox[3] - t.bbox[1]
                        return float((bw * bh) * (t.score ** 0.5))
                    best = max(active_tracks, key=score_fn)
                    self.primary_track_id = best.track_id

            for t_id, track in self.tracks.items():
                track.is_primary = (t_id == self.primary_track_id)

        return list(self.tracks.values())
