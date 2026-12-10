"""Session-isolated frame processing using existing application observation contracts.

The caller supplies rechecked authority and operator-verified evidence. An empty
configuration never runs a detector or invents negative results. No media storage,
audio processing, registry promotion or local webcam access exists here.
"""

import hashlib
import time
from dataclasses import dataclass
from uuid import UUID

import numpy as np
from neuroproctor.modules.observations.contracts import (
    BoundingBox,
    FrameObservation,
    ObjectObservation,
    PersonObservation,
)

from monitoring.qualification import DetectorEvidence
from monitoring.tracking import ObjectTracker


@dataclass(frozen=True)
class SessionKey:
    institution_id: UUID
    attempt_id: UUID
    participant_id: str
    session_id: UUID


class UnifiedInferenceService:
    def __init__(
        self,
        detectors=None,
        evidence=None,
        *,
        experimental_enabled=False,
        maximum_sessions=2,
        idle_timeout_seconds=60,
    ):
        if not 1 <= maximum_sessions <= 4 or not 1 <= idle_timeout_seconds <= 300:
            raise ValueError("Invalid inference session limits")
        self.detectors, self.evidence = detectors or {}, evidence or {}
        self.enabled = experimental_enabled
        self.maximum_sessions, self.idle_timeout = maximum_sessions, idle_timeout_seconds
        self.sessions = {}
        for capability, detector in self.detectors.items():
            if capability not in {"phone", "person"}:
                raise ValueError("Unvalidated head/eye modules remain diagnostic")
            e = self.evidence.get(capability)
            if e is not None and (
                not isinstance(e, DetectorEvidence)
                or e.capability != capability
                or e.model_sha256 != detector.metadata["sha256"]
            ):
                raise ValueError("Detector evidence binding mismatch")

    def close(self, key):
        self.sessions.pop(key, None)

    def process(
        self,
        key,
        rgb,
        *,
        pts,
        timebase_num,
        timebase_den,
        segment_id,
        authorized=False,
        source="camera",
    ):
        if authorized is not True or source != "camera":
            raise PermissionError("Only currently authorized webcam video may be analyzed")
        if (
            not isinstance(key, SessionKey)
            or not key.participant_id
            or not isinstance(rgb, np.ndarray)
            or rgb.dtype != np.uint8
            or rgb.ndim != 3
            or rgb.shape[2] != 3
            or not 16 <= rgb.shape[0] <= 2160
            or not 16 <= rgb.shape[1] <= 3840
        ):
            raise ValueError("Invalid session/frame")
        # Validate time metadata before advancing tracker state or running models.
        base = FrameObservation(
            pts=pts,
            timebase_num=timebase_num,
            timebase_den=timebase_den,
            segment_id=segment_id,
            frame_sha256=hashlib.sha256(np.ascontiguousarray(rgb).tobytes()).hexdigest(),
            person_count=0,
            uncertainty=1,
            status="NOT_ANALYZED",
        )
        now = time.monotonic()
        for expired in [k for k, s in self.sessions.items() if now - s["seen"] > self.idle_timeout]:
            self.close(expired)
        if key not in self.sessions:
            if len(self.sessions) >= self.maximum_sessions:
                raise RuntimeError("INFERENCE_BACKPRESSURE")
            self.sessions[key] = {
                "tracker": ObjectTracker(),
                "segment": segment_id,
                "seen": now,
                "last_pts": None,
                "timebase": (timebase_num, timebase_den),
            }
        session = self.sessions[key]
        if session["segment"] != segment_id or session["timebase"] != (timebase_num, timebase_den):
            session["tracker"].reset()
            session.update(segment=segment_id, timebase=(timebase_num, timebase_den), last_pts=None)
        if session["last_pts"] is not None and pts <= session["last_pts"]:
            raise ValueError("Frame timestamp replay rejected")
        session.update(last_pts=pts, seen=now)
        capabilities = dict.fromkeys(("phone", "person", "head_pose", "eye"), "NOT_ANALYZED")
        models, detections = {}, []
        for name, detector in self.detectors.items():
            evidence = self.evidence.get(name)
            if not self.enabled or evidence is None or evidence.status() != "EXPERIMENTAL_ELIGIBLE":
                continue
            try:
                rows = detector.detect(rgb)
                if any(r["label"] != name for r in rows):
                    raise ValueError("Detector output class mismatch")
                # Geometry, score and lineage validated before use or state update.
                for row in rows:
                    if row.get("model_sha256") != evidence.model_sha256:
                        raise ValueError("Output model binding mismatch")
                    BoundingBox(
                        xmin=row["box"][0],
                        ymin=row["box"][1],
                        xmax=row["box"][2],
                        ymax=row["box"][3],
                    )
                    ObjectObservation(
                        label="phone",
                        bbox=BoundingBox(
                            xmin=row["box"][0],
                            ymin=row["box"][1],
                            xmax=row["box"][2],
                            ymax=row["box"][3],
                        ),
                        confidence=row["score"],
                    )
                if len(rows) > (16 if name == "person" else 32):
                    raise ValueError("Detection count bound exceeded")
                detections.extend(rows)
                models[name], capabilities[name] = evidence.model_sha256, "OBSERVED"
            except Exception:
                # Failed inference is unknown, never an observed absence.
                capabilities[name] = "UNCERTAIN"
        tracked = session["tracker"].update(detections, pts * timebase_num / timebase_den)
        people, objects = [], []
        for row in tracked:
            box = BoundingBox(
                xmin=row["box"][0], ymin=row["box"][1], xmax=row["box"][2], ymax=row["box"][3]
            )
            if row["label"] == "person":
                people.append(
                    PersonObservation(
                        track_id=row["track_id"],
                        bbox=box,
                        confidence=row["score"],
                        is_primary=False,
                    )
                )
            else:
                objects.append(
                    ObjectObservation(
                        label="phone", bbox=box, confidence=row["score"], track_id=row["track_id"]
                    )
                )
        # A visible person is not necessarily the enrolled student. Identity and
        # phone ownership are deliberately not inferred from spatial proximity.
        observed = "OBSERVED" in capabilities.values()
        return base.model_copy(
            update={
                "persons": tuple(people),
                "objects": tuple(objects),
                "person_count": len(people),
                "pose": None,
                "status": "OBSERVED" if observed else "NOT_ANALYZED",
                "uncertainty": 1.0 - min((r["score"] for r in detections), default=0.0),
                "capabilities": capabilities,
                "capability_models": models,
            }
        )
