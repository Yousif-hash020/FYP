"""Private, bounded session state around reusable facial models.

The injected authorizer is an integration port, not a second identity system.
No camera, LiveKit connection, enrollment lookup or persistence occurs here.
"""

import threading
import time
from collections import deque
from dataclasses import dataclass, field
from uuid import UUID

import cv2
import numpy as np

from neuroproctor_face.detection import validate_rgb
from neuroproctor_face.geometry import (
    PoseConfig,
    PoseState,
    classify_pupil,
    eye_direction,
    pose_angles,
)
from neuroproctor_face.temporal import TemporalState


@dataclass(frozen=True)
class SessionRef:
    institution_id: UUID
    attempt_id: UUID
    session_id: UUID
    generation: int = 1

    def __post_init__(self):
        if (
            not all(
                isinstance(v, UUID) for v in (self.institution_id, self.attempt_id, self.session_id)
            )
            or type(self.generation) is not int
            or self.generation < 1
        ):
            raise ValueError("Existing application scope identifiers required")


@dataclass
class SessionState:
    pose: PoseState
    touched: float = field(default_factory=time.monotonic)
    timestamp: int | None = None
    processed_at: int | None = None
    temporal: dict = field(
        default_factory=lambda: {name: TemporalState() for name in ("face", "head", "eye")}
    )
    eye_history: deque = field(default_factory=lambda: deque(maxlen=5))

    def reset(self):
        self.pose.reset()
        self.eye_history.clear()
        for state in self.temporal.values():
            state.reset()


class FacePipeline:
    def __init__(
        self,
        detector,
        landmarks=None,
        *,
        authorize=None,
        pose_config=None,
        head_estimator=None,
        gaze_estimator=None,
        maximum_sessions=4,
        maximum_faces=32,
        idle_seconds=60.0,
        sample_interval_ms=100,
        maximum_gap_ms=1000,
        enable_head=True,
        enable_eyes=True,
        emit_temporal=False,
        pad_model=None,
        verification_model=None,
        reference_supplier=None,
        enable_pad_diagnostics=False,
        enable_verification_diagnostics=False,
    ):
        if (
            not 1 <= maximum_sessions <= 32
            or type(maximum_faces) is not int
            or not 1 <= maximum_faces <= 1000
            or not 1 <= idle_seconds <= 3600
            or not 0 <= sample_interval_ms <= 1000
            or not 100 <= maximum_gap_ms <= 10_000
        ):
            raise ValueError("Invalid bounded pipeline configuration")
        self.detector, self.landmarks, self.authorize = detector, landmarks, authorize
        self.maximum_faces = maximum_faces
        self.head_estimator, self.gaze_estimator = head_estimator, gaze_estimator
        self.pose_config, self.maximum_sessions, self.idle_seconds = (
            PoseConfig() if pose_config is None else pose_config,
            maximum_sessions,
            idle_seconds,
        )
        self.interval, self.maximum_gap = sample_interval_ms, maximum_gap_ms
        self.enable_head, self.enable_eyes, self.emit_temporal = (
            enable_head,
            enable_eyes,
            emit_temporal,
        )
        self.pad_model, self.verification_model, self.reference_supplier = (
            pad_model,
            verification_model,
            reference_supplier,
        )
        self.enable_pad, self.enable_verification = (
            enable_pad_diagnostics,
            enable_verification_diagnostics,
        )
        self.sessions = {}
        self.lock = threading.RLock()
        self.closed = False

    def permitted(self, scope):
        if (
            not isinstance(scope, SessionRef)
            or self.authorize is None
            or self.authorize(scope) is not True
        ):
            raise PermissionError("Current application frame authority required")

    def _state(self, scope):
        now = time.monotonic()
        for key in tuple(self.sessions):
            if now - self.sessions[key].touched >= self.idle_seconds:
                self.sessions.pop(key).reset()
        if scope not in self.sessions:
            if len(self.sessions) >= self.maximum_sessions:
                raise RuntimeError("FACE_PIPELINE_CAPACITY")
            self.sessions[scope] = SessionState(PoseState(self.pose_config))
        return self.sessions[scope]

    def request_calibration(self, session_id):
        self.permitted(session_id)
        with self.lock:
            if self.closed:
                raise RuntimeError("Pipeline is closed")
            self._state(session_id).pose.request_calibration()

    def process_frame(self, frame, session_id, timestamp_ms):
        self.permitted(session_id)
        if type(timestamp_ms) is not int or not 0 <= timestamp_ms <= 9_007_199_254_740_991:
            raise ValueError("A nonnegative integer media timestamp is required")
        began = time.perf_counter()
        with self.lock:
            if self.closed:
                raise RuntimeError("Pipeline is closed")
            state = self._state(session_id)
            if state.timestamp is not None and timestamp_ms <= state.timestamp:
                raise ValueError("Replayed or out-of-order facial frame")
            gap_events = []
            if state.timestamp is not None and timestamp_ms - state.timestamp > self.maximum_gap:
                if self.emit_temporal:
                    gap_events = [
                        temporal.event("END", temporal.last)
                        for temporal in state.temporal.values()
                        if temporal.emitted
                    ]
                state.reset()
            state.timestamp, state.touched = timestamp_ms, time.monotonic()
            result = {
                "session_id": str(session_id.session_id),
                "timestamp_ms": timestamp_ms,
                "scope": {
                    "institution_id": str(session_id.institution_id),
                    "attempt_id": str(session_id.attempt_id),
                    "generation": session_id.generation,
                },
                "face": {"detected": None, "count": None, "boxes": [], "quality": "UNAVAILABLE"},
                "landmarks": {"available": False, "count": 0},
                "head_pose": {
                    "direction": "UNKNOWN",
                    "angles": None,
                    "relative_angles": None,
                    "confidence": None,
                    "status": "EXPERIMENTAL",
                    "calibrated": False,
                },
                "eye_direction": {
                    "direction": "UNKNOWN",
                    "confidence": None,
                    "status": "HEURISTIC_UNVALIDATED",
                },
                "verification": {"status": "DISABLED"},
                "anti_spoofing": {"status": "DISABLED"},
                "status": "UNAVAILABLE",
                "error": None,
                "models": {},
                "observations": gap_events,
                "timings_ms": {},
                "production_accepted": False,
            }
            if state.processed_at is not None and timestamp_ms - state.processed_at < self.interval:
                result["status"] = "SKIPPED_SAMPLING"
                return result
            state.processed_at = timestamp_ms
            try:
                validate_rgb(frame)
                if self.detector is None:
                    result["error"] = "FACE_MODEL_NOT_CONFIGURED"
                else:
                    tick = time.perf_counter()
                    faces = self.detector.detect(frame)
                    result["timings_ms"]["face_detection"] = (time.perf_counter() - tick) * 1000
                    result["models"]["face"] = {
                        "id": self.detector.model_id,
                        "device": self.detector.device,
                    }
                    self._validate_faces(faces, frame.shape)
                    result["face"] = {
                        "detected": bool(faces),
                        "count": len(faces),
                        "boxes": faces,
                        "quality": "NO_FACE"
                        if not faces
                        else "MULTIPLE_FACES"
                        if len(faces) > 1
                        else "DETECTED",
                    }
                    result["status"] = "DIAGNOSTIC_ONLY"
                    if len(faces) == 1:
                        self._single(frame, faces[0], state, result)
                        self._optional(frame, faces[0], session_id, result)
                    else:
                        state.pose.reset()
                        state.eye_history.clear()
                    if self.emit_temporal:
                        face_signal = (
                            "FACE_NOT_VISIBLE"
                            if not faces
                            else "MULTIPLE_FACES_VISIBLE"
                            if len(faces) > 1
                            else None
                        )
                        head = result["head_pose"]["direction"]
                        eye = result["eye_direction"]["direction"]
                        for name, candidate in (
                            ("face", face_signal),
                            (
                                "head",
                                "HEAD_" + head if head not in {"UNKNOWN", "FORWARD"} else None,
                            ),
                            ("eye", "EYE_" + eye if eye not in {"UNKNOWN", "CENTER"} else None),
                        ):
                            result["observations"].extend(
                                state.temporal[name].update(candidate, timestamp_ms)
                            )
            except (ValueError, cv2.error, RuntimeError):
                state.reset()
                result["status"], result["error"] = "UNAVAILABLE", "FACIAL_INPUT_OR_RUNTIME_FAILURE"
                result["face"] = {
                    "detected": None,
                    "count": None,
                    "boxes": [],
                    "quality": "UNAVAILABLE",
                }
                result["observations"] = []
                result["landmarks"] = {"available": False, "count": 0}
                result["head_pose"].update(
                    direction="UNKNOWN", angles=None, relative_angles=None, calibrated=False
                )
                result["eye_direction"]["direction"] = "UNKNOWN"
            try:
                self.permitted(session_id)
            except PermissionError:
                self.sessions.pop(session_id).reset()
                raise
            result["timings_ms"]["combined"] = (time.perf_counter() - began) * 1000
            return result

    def _validate_faces(self, faces, shape):
        if not isinstance(faces, list) or len(faces) > self.maximum_faces:
            raise ValueError("Invalid face result")
        for face in faces:
            box = np.asarray(face["bbox"])
            if (
                box.shape != (4,)
                or not np.isfinite(box).all()
                or min(box[:2]) < 0
                or box[2] > shape[1]
                or box[3] > shape[0]
                or min(box[2:] - box[:2]) <= 0
            ):
                raise ValueError("Face outside current frame")
            score = face.get("confidence")
            if score is not None and (not np.isfinite(score) or not 0 <= score <= 1):
                raise ValueError("Invalid model detection confidence")

    def _optional(self, frame, face, scope, result):
        if result["face"]["quality"] == "INSUFFICIENT":
            return
        if self.enable_pad:
            tick = time.perf_counter()
            try:
                result["anti_spoofing"] = (
                    {"status": "MODEL_NOT_CONFIGURED"}
                    if self.pad_model is None
                    else self.pad_model.diagnose(frame, face["bbox"])
                )
            except (ValueError, RuntimeError, cv2.error):
                result["anti_spoofing"] = {"status": "UNAVAILABLE", "decision": None}
            result["timings_ms"]["pad"] = (time.perf_counter() - tick) * 1000
        if self.enable_verification:
            tick = time.perf_counter()
            try:
                result["verification"] = (
                    {"status": "MODEL_NOT_CONFIGURED"}
                    if self.verification_model is None or self.reference_supplier is None
                    else self.verification_model.compare(scope, frame, self.reference_supplier)
                )
            except (ValueError, RuntimeError, cv2.error):
                result["verification"] = {"status": "UNAVAILABLE", "decision": None}
            result["timings_ms"]["verification"] = (time.perf_counter() - tick) * 1000

    def _single(self, frame, face, state, result):
        x1, y1, x2, y2 = map(int, face["bbox"])
        gray = cv2.cvtColor(frame, cv2.COLOR_RGB2GRAY)
        crop = gray[y1:y2, x1:x2]
        # Evaluate spatial detail at a fixed face scale. Raw-pixel Laplacian
        # variance drops when the same source image is upsampled, which made
        # otherwise identical 720p frames abstain while 480p frames passed.
        quality_crop = (
            cv2.resize(crop, (64, 64), interpolation=cv2.INTER_AREA)
            if min(crop.shape) >= 40
            else None
        )
        if (
            min(crop.shape) < 40
            or float(crop.mean()) < 25
            or float(crop.mean()) > 235
            or float(crop.std()) < 8
            or quality_crop is None
            or cv2.Laplacian(quality_crop, cv2.CV_64F).var() < 10
        ):
            result["face"]["quality"] = "INSUFFICIENT"
            state.pose.reset()
            state.eye_history.clear()
            return
        if self.landmarks is None:
            result["error"] = "LANDMARK_MODEL_NOT_CONFIGURED"
            state.pose.reset()
            state.eye_history.clear()
            return
        tick = time.perf_counter()
        points = self.landmarks.detect(frame, face["bbox"])
        result["timings_ms"]["landmarks"] = (time.perf_counter() - tick) * 1000
        result["models"]["landmarks"] = {
            "id": self.landmarks.model_id,
            "device": getattr(self.landmarks, "device", "cpu"),
        }
        if points is None or points.shape != (68, 2) or not np.isfinite(points).all():
            result["error"] = "LANDMARKS_UNAVAILABLE"
            state.pose.reset()
            state.eye_history.clear()
            return
        result["landmarks"] = {"available": True, "count": 68}
        result["face"]["quality"] = "HEURISTIC_QUALITY_PASSED"
        tick = time.perf_counter()
        pose = pose_angles(
            points,
            frame.shape[1],
            frame.shape[0],
            maximum_error=self.pose_config.maximum_reprojection_ratio,
        )
        angles = None if pose is None else pose[0]
        if self.enable_head and self.head_estimator is not None:
            angles = self.head_estimator.estimate(frame, face["bbox"])
            pose = None
            result["models"]["head"] = {
                "id": self.head_estimator.model_id,
                "device": self.head_estimator.device,
            }
            result["head_pose"]["status"] = "PRETRAINED_UNQUALIFIED"
        if self.enable_head:
            direction, relative = state.pose.observe(angles)
            result["head_pose"].update(
                direction=direction,
                angles=None if angles is None else angles.tolist(),
                relative_angles=relative,
                calibrated=state.pose.baseline is not None,
                reprojection_ratio=None if pose is None else pose[1],
                camera_intrinsics="LEARNED_CAMERA_RELATIVE"
                if self.head_estimator is not None
                else "APPROXIMATE_MAX_FRAME_DIMENSION_FOCAL",
            )
            raw_offsets = (
                None
                if angles is None or state.pose.baseline is None
                else angles - state.pose.baseline
            )
            result["head_pose"]["raw_direction"] = state.pose.direction(raw_offsets)
        result["timings_ms"]["head_pose"] = (time.perf_counter() - tick) * 1000
        tick = time.perf_counter()
        if self.enable_eyes and self.gaze_estimator is not None:
            state.eye_history.clear()
            gaze = self.gaze_estimator.estimate(frame, face["bbox"])
            result["eye_direction"].update(
                direction=self.gaze_estimator.direction(gaze),
                status="PRETRAINED_CAMERA_GAZE_UNQUALIFIED",
                camera_angles=None if gaze is None else gaze.tolist(),
            )
            result["models"]["gaze"] = {
                "id": self.gaze_estimator.model_id,
                "device": self.gaze_estimator.device,
            }
        elif self.enable_eyes and angles is not None:
            direction, position = eye_direction(gray, points, head_angles=angles)
            result["eye_direction"]["raw_direction"] = direction
            if position is None:
                state.eye_history.clear()
            else:
                state.eye_history.append(position)
                result["eye_direction"]["direction"] = classify_pupil(
                    np.mean(state.eye_history, axis=0)
                )
        else:
            state.eye_history.clear()
        result["timings_ms"]["eyes"] = (time.perf_counter() - tick) * 1000

    def close_session(self, session_id):
        with self.lock:
            state = self.sessions.pop(session_id, None)
            if state is not None:
                state.reset()

    def close(self):
        with self.lock:
            self.closed = True
            for state in self.sessions.values():
                state.reset()
            self.sessions.clear()
            for model in (self.head_estimator, self.gaze_estimator):
                closer = getattr(model, "close", None)
                if closer is not None:
                    closer()
            self.head_estimator = self.gaze_estimator = None
            if self.landmarks is not self.detector:
                closer = getattr(self.landmarks, "close", None)
                if closer is not None:
                    closer()
            closer = getattr(self.detector, "close", None)
            if closer is not None:
                closer()
            self.detector = self.landmarks = None
            closer = getattr(self.pad_model, "close", None)
            if closer is not None:
                closer()
            self.pad_model = self.verification_model = self.reference_supplier = None
