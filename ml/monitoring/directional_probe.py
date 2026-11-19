"""Labeled synthetic geometry checks, never independent face/gaze qualification.

Euler rotations and drawn pupil locations supply exact mathematical labels.
These bypass face detection/landmark prediction and cannot measure human accuracy.
"""

import json
import math
from pathlib import Path

import cv2
import numpy as np

from monitoring.face import MODEL_POINTS, OrientationState, eye_direction, pose_angles


def projected_pose(pitch, yaw, roll):
    x, y, z = map(math.radians, (pitch, yaw, roll))
    rx = np.array([[1, 0, 0], [0, math.cos(x), -math.sin(x)], [0, math.sin(x), math.cos(x)]])
    ry = np.array([[math.cos(y), 0, math.sin(y)], [0, 1, 0], [-math.sin(y), 0, math.cos(y)]])
    rz = np.array([[math.cos(z), -math.sin(z), 0], [math.sin(z), math.cos(z), 0], [0, 0, 1]])
    rotation, _ = cv2.Rodrigues(rz @ ry @ rx)
    camera = np.array([[640, 0, 320], [0, 640, 240], [0, 0, 1]], dtype=np.float64)
    points, _ = cv2.projectPoints(
        MODEL_POINTS, rotation, np.array([0.0, 0.0, 1600.0]), camera, np.zeros((4, 1))
    )
    landmarks = np.zeros((68, 2), dtype=np.float64)
    landmarks[[30, 8, 36, 45, 48, 54]] = points.reshape(6, 2)
    return landmarks


def eyes(left, right=None, *, closed=False):
    gray = np.full((140, 280), 240, dtype=np.uint8)
    landmarks = np.zeros((68, 2), dtype=np.float64)
    shape = np.array([[20, 60], [36, 40], [84, 40], [100, 60], [84, 80], [36, 80]])
    for start, offset, pupil in ((36, 0, left), (42, 130, left if right is None else right)):
        polygon = shape + (offset, 0)
        if closed:
            polygon[:, 1] = 60
        landmarks[start : start + 6] = polygon
        cv2.circle(gray, (offset + pupil[0], pupil[1]), 6, 0, -1)
    return gray, landmarks


def evaluate():
    rows = []
    for angles, expected in (
        ((0, 0, 0), "FORWARD"),
        ((0, -30, 0), "LOOKING_LEFT"),
        ((0, 30, 0), "LOOKING_RIGHT"),
        ((-25, 0, 0), "LOOKING_UP"),
        ((25, 0, 0), "LOOKING_DOWN"),
        ((0, 0, 25), "TILTED"),
        ((0, 0, -25), "TILTED"),
    ):
        recovered = pose_angles(projected_pose(*angles), 640, 480)
        assert recovered is not None
        error = float(np.max(np.abs(recovered - np.array(angles))))
        state = OrientationState()
        state.observe(np.zeros(3), calibrate=True)
        for _ in range(5):
            actual, _ = state.observe(recovered)
        rows.append(
            {
                "kind": "head_geometry",
                "angles": list(angles),
                "expected": expected,
                "actual": actual,
                "max_angular_error_degrees": error,
                "passed": actual == expected and error < 0.01,
            }
        )
    for pupil, expected in (
        ((60, 60), "CENTER"),
        ((42, 60), "LOOKING_LEFT"),
        ((78, 60), "LOOKING_RIGHT"),
        ((60, 50), "LOOKING_UP"),
        ((60, 70), "LOOKING_DOWN"),
    ):
        actual = eye_direction(*eyes(pupil))
        rows.append(
            {
                "kind": "pupil_geometry",
                "pupil": list(pupil),
                "expected": expected,
                "actual": actual,
                "passed": actual == expected,
            }
        )
    for name, frame in (
        ("binocular_conflict", eyes((42, 60), (78, 60))),
        ("closed_eyes", eyes((60, 60), closed=True)),
        ("no_dark_region", (np.full((140, 280), 240, dtype=np.uint8), eyes((60, 60))[1])),
    ):
        actual = eye_direction(*frame)
        rows.append(
            {"kind": name, "expected": "UNKNOWN", "actual": actual, "passed": actual == "UNKNOWN"}
        )
    uncalibrated = OrientationState().observe(np.array([0, 30, 0]))[0]
    rows.append(
        {
            "kind": "uncalibrated",
            "expected": "UNKNOWN",
            "actual": uncalibrated,
            "passed": uncalibrated == "UNKNOWN",
        }
    )
    return {
        "status": "PASS" if all(row["passed"] for row in rows) else "FAIL",
        "label_source": "DECLARED_EULER_ROTATIONS_AND_DRAWN_PUPIL_GEOMETRY",
        "scope": "ALGORITHM_GEOMETRY_ONLY_BYPASSES_FACE_AND_LANDMARK_DETECTION",
        "cases": rows,
        "passed": sum(row["passed"] for row in rows),
        "total": len(rows),
        "human_directional_accuracy": None,
        "independent_acceptance_set": False,
        "model_qualified": False,
        "alerts_enabled": False,
    }


if __name__ == "__main__":
    report = evaluate()
    Path("ml/reports/sprint25-directional-geometry-20261028.json").write_text(
        json.dumps(report, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps(report))
    raise SystemExit(0 if report["status"] == "PASS" else 1)
