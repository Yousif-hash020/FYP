"""Controlled perturbations of one reused frame; never independent accuracy data."""

import json
from uuid import uuid4

import cv2
import numpy as np
import torch
from bootstrap import ROOT

from neuroproctor_face import FacePipeline, SessionRef
from neuroproctor_face.detection import DlibLandmarks, YuNetDetector


def main():
    output = ROOT / "reports/controlled-perturbations.json"
    if output.exists():
        raise ValueError("Preserve earlier evidence")
    torch.set_num_threads(2)
    cv2.setNumThreads(2)
    torch.cuda.set_per_process_memory_fraction(0.25)
    video = ROOT.parent / ".local_ai_staging/sania_surveillance/test_videos/headpose-detection.mp4"
    capture = cv2.VideoCapture(str(video))
    capture.set(cv2.CAP_PROP_POS_FRAMES, 97)
    ok, bgr = capture.read()
    capture.release()
    if not ok:
        raise ValueError("Original frame unavailable")
    rgb = cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)
    detector = YuNetDetector(ROOT / ".local/yunet.onnx", device="cuda", compiled=True)
    landmarks = DlibLandmarks(
        ROOT.parent
        / ".local_ai_staging/sania_surveillance/original_models"
        / "shape_predictor_68_face_landmarks.dat"
    )
    face = detector.detect(rgb)[0]
    points = landmarks.detect(rgb, face["bbox"])
    if points is None:
        raise ValueError("Selected reference landmarks unavailable")
    occluded = rgb.copy()
    x1, y1 = np.maximum(0, points[36:48].min(axis=0).astype(int) - 8)
    x2, y2 = points[36:48].max(axis=0).astype(int) + 9
    occluded[y1:y2, x1:x2] = 127
    variants = {
        "original_1024x656": rgb,
        "resize_320x205": cv2.resize(rgb, (320, 205)),
        "resize_640x410": cv2.resize(rgb, (640, 410)),
        "resize_1280x820": cv2.resize(rgb, (1280, 820)),
        "darken_to_15_percent": (rgb.astype(float) * 0.15).astype(np.uint8),
        "gaussian_blur_31": cv2.GaussianBlur(rgb, (31, 31), 12),
        "synthetic_eye_occlusion": occluded,
        "uniform_no_face": np.full_like(rgb, 127),
    }
    key = SessionRef(uuid4(), uuid4(), uuid4())
    pipeline = FacePipeline(detector, landmarks, authorize=lambda k: k == key)
    results = {}
    for name, frame in variants.items():
        pipeline.close_session(key)
        result = pipeline.process_frame(frame, key, 0)
        assert result["head_pose"]["direction"] == "UNKNOWN"  # No neutral calibration supplied.
        if "darken" in name or "occlusion" in name or "no_face" in name:
            assert result["eye_direction"]["direction"] == "UNKNOWN"
        results[name] = result
    pipeline.close()
    output.write_text(
        json.dumps(
            {
                "source": "headpose-detection.mp4 frame 97",
                "independent_accuracy": False,
                "actual_glasses_or_attack_testing": False,
                "processed_cases": len(results),
                "cases": results,
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    print(json.dumps({"controlled_cases": len(results), "independent_accuracy": False}))


if __name__ == "__main__":
    main()
