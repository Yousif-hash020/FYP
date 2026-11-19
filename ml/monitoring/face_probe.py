"""CPU functional diagnostics with explicit reference-media decode failures."""

import json
import time
from collections import Counter
from pathlib import Path

import cv2
import numpy as np

from monitoring.face import FaceDiagnostics, OrientationState


def main():
    base = Path(".local_ai_staging/sania_surveillance")
    started = time.perf_counter()
    face = FaceDiagnostics(base / "original_models/shape_predictor_68_face_landmarks.dat")
    load_seconds = time.perf_counter() - started
    rows, failures = [], []
    for name in ("headpose-detection.mp4", "gaze-detection.mp4"):
        cap = cv2.VideoCapture(str(base / "test_videos" / name))
        if not cap.isOpened():
            failures.append({"video": name, "error": "OPEN_FAILED"})
            continue
        state = OrientationState()
        try:
            count = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
            for index in np.linspace(0, count - 1, 12, dtype=int):
                cap.set(cv2.CAP_PROP_POS_FRAMES, int(index))
                ok, frame = cap.read()
                if not ok:
                    state.reset()
                    failures.append({"video": name, "frame": int(index), "error": "DECODE_FAILED"})
                    continue
                tick = time.perf_counter()
                result = face.estimate(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB), state)
                rows.append(
                    {
                        "video": name,
                        "frame": int(index),
                        "seconds": time.perf_counter() - tick,
                        **result,
                    }
                )
        finally:
            cap.release()
    blank = face.estimate(np.zeros((480, 640, 3), dtype=np.uint8), OrientationState())
    assert blank["head_direction"] == blank["eye_direction"] == "UNKNOWN"
    report = {
        "status": "FUNCTIONAL_WITH_MEDIA_ERRORS" if failures else "FUNCTIONAL_TEST_PASSED",
        "device": "cpu",
        "dlib_cuda": False,
        "runtime_distribution": "dlib-bin==20.0.1.post1; third-party PyPI binary distribution",
        "load_seconds": load_seconds,
        "requested_frames": 24,
        "processed_frames": len(rows),
        "failures": failures,
        "landmark_frames": sum(r["landmarks"] is not None for r in rows),
        "quality_counts": dict(Counter(r["quality"] for r in rows)),
        "frames": rows,
        "blank_frame": blank,
        "directional_accuracy": None,
        "independent_ground_truth": False,
        "calibration_performed": False,
        "alerts_enabled": False,
        "application_enabled": False,
    }
    Path("ml/reports/face-diagnostics-functional-20261028.json").write_text(
        json.dumps(report, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps({k: v for k, v in report.items() if k not in {"frames", "blank_frame"}}))


if __name__ == "__main__":
    main()
