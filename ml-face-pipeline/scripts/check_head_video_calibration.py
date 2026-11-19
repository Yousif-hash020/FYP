"""Correct sparse calibration sampling using four additional consecutive frames."""

import cv2
import numpy as np
import torch
from benchmark_independent import letterbox
from optimization2 import OUT, ROOT, V2, read, save

from neuroproctor_face.geometry import PoseConfig, PoseState
from neuroproctor_face.learned import LearnedHeadPose
from neuroproctor_face.scrfd import SCRFDDetector


def main():
    original = read(OUT / "head-video.json")
    assert original["records"][0]["source_frame"] == 0
    if (OUT / "head-video-dense-calibration.json").exists():
        raise ValueError("Preserve completed calibration experiment")
    if torch.cuda.mem_get_info()[0] < 1024**3:
        raise RuntimeError("GPU busy")
    torch.cuda.set_per_process_memory_fraction(0.45)
    torch.set_num_threads(2)
    cv2.setNumThreads(2)
    cap = cv2.VideoCapture(str(ROOT / ".local/independent-v1/Example-Person08.mpg"))
    detector = SCRFDDetector(V2 / "scrfd-10g.onnx", input_size=640, threshold=0.3)
    model = LearnedHeadPose(V2 / "6drepnet-hf.pth", margin=0.15, axis_signs=(-1, 1, 1))
    calibration = [original["records"][0]["angles"]]
    try:
        cap.read()  # Frame0 already inferred in the preserved benchmark.
        for _ in range(4):
            ok, bgr = cap.read()
            assert ok
            rgb = letterbox(cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB), 640, 480)
            faces = detector.detect(rgb)
            value = model.estimate(rgb, faces[0]["bbox"]) if len(faces) == 1 else None
            calibration.append(None if value is None else value.tolist())
        results = {}
        for pitch in [10, 5]:
            state = PoseState(
                PoseConfig(yaw_threshold=20, pitch_threshold=pitch, roll_threshold=20)
            )
            state.request_calibration()
            for value in calibration:
                state.observe(value)
            labels = [
                state.observe(r["angles"])[0] for r in original["records"] if r["source_frame"] > 4
            ]
            results[str(pitch)] = {
                "calibrated": state.baseline is not None,
                "labels": labels,
                "unknown_frames": labels.count("UNKNOWN"),
                "transitions": sum(a != b for a, b in zip(labels, labels[1:], strict=False)),
            }
        save(
            "head-video-dense-calibration.json",
            {
                "additional_inference_frames": 4,
                "consecutive_calibration_frame_indices": [0, 1, 2, 3, 4],
                "reference_angles": calibration,
                "std_degrees": np.std(calibration, axis=0).tolist()
                if all(r is not None for r in calibration)
                else None,
                "retained_gate_max_std_degrees": 3.0,
                "existing_sparse_benchmark_preserved": True,
                "profiles": results,
                "video_accuracy": None,
                "limitation": (
                    "Unlabeled initial reference; temporal stability and calibration "
                    "functionality only. This does not establish neutral pose or "
                    "directional accuracy."
                ),
                "application_enabled": False,
            },
        )
        print(
            {k: {m: v for m, v in r.items() if m != "labels"} for k, r in results.items()},
            flush=True,
        )
    finally:
        cap.release()
        detector.close()
        model.close()


if __name__ == "__main__":
    main()
