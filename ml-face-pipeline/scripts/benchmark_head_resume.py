"""Matched threshold stability on a real cached video; no accuracy labels."""

import time
from collections import Counter

import cv2
import torch
from benchmark_independent import letterbox
from evaluate import Monitor, stats
from optimization2 import OUT, ROOT, V2, save, sha

from neuroproctor_face.geometry import PoseConfig, PoseState
from neuroproctor_face.learned import LearnedHeadPose
from neuroproctor_face.scrfd import SCRFDDetector


def main():
    if (OUT / "head-video.json").exists():
        raise ValueError("Preserve measured video evidence")
    torch.set_num_threads(2)
    cv2.setNumThreads(2)
    if torch.cuda.mem_get_info()[0] < 1024**3:
        raise RuntimeError("GPU busy")
    torch.cuda.set_per_process_memory_fraction(0.45)
    torch.cuda.reset_peak_memory_stats()
    path = ROOT / ".local/independent-v1/Example-Person08.mpg"
    capture = cv2.VideoCapture(str(path))
    count = int(capture.get(cv2.CAP_PROP_FRAME_COUNT))
    fps = capture.get(cv2.CAP_PROP_FPS)
    step = max(1, count // 120)
    detector = SCRFDDetector(V2 / "scrfd-10g.onnx", input_size=640, threshold=0.3)
    head = LearnedHeadPose(V2 / "6drepnet-hf.pth", margin=0.15, axis_signs=(-1, 1, 1))
    states = {
        p: PoseState(PoseConfig(yaw_threshold=20, pitch_threshold=p, roll_threshold=20))
        for p in [10, 5]
    }
    for state in states.values():
        state.request_calibration()
    observations = []
    latency = []
    monitor = Monitor()
    try:
        index = 0
        while len(observations) < 120:
            ok, bgr = capture.read()
            if not ok:
                break
            if index % step == 0:
                tick = time.perf_counter()
                rgb = letterbox(cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB), 640, 480)
                faces = detector.detect(rgb)
                angles = head.estimate(rgb, faces[0]["bbox"]) if len(faces) == 1 else None
                measured = {str(p): state.observe(angles)[0] for p, state in states.items()}
                latency.append((time.perf_counter() - tick) * 1000)
                observations.append(
                    {
                        "source_frame": index,
                        "source_time_seconds": index / fps,
                        "angles": None if angles is None else angles.tolist(),
                        "directions": measured,
                    }
                )
            index += 1
        summaries = {}
        for p, state in states.items():
            labels = [r["directions"][str(p)] for r in observations]
            summaries[str(p)] = {
                "counts": dict(Counter(labels)),
                "transitions": sum(a != b for a, b in zip(labels, labels[1:], strict=False)),
                "calibrated": state.baseline is not None,
                "reference_angles": None if state.baseline is None else state.baseline.tolist(),
            }
        save(
            "head-video.json",
            {
                "source_sha256": sha(path),
                "samples": len(observations),
                "resolution": [640, 480],
                "sampling": (
                    "120 evenly sampled decoded frames; actual source timestamps; not "
                    "a paced realtime queue"
                ),
                "scope": "Detector+head only; no FAN/gaze/network/audio",
                "calibration": (
                    "Existing five-frame low-variance calibration gate, no labeled neutral claim"
                ),
                "profiles_pitch_threshold": summaries,
                "latency": stats(latency),
                "resources": monitor.close(),
                "peak_torch_allocated_bytes": torch.cuda.max_memory_allocated(),
                "records": observations,
                "video_direction_accuracy": None,
                "stability_not_accuracy": True,
                "application_enabled": False,
            },
        )
        print(
            {
                "frames": len(observations),
                "profiles": summaries,
                "FPS": stats(latency)["fps_inverse_mean"],
            },
            flush=True,
        )
    finally:
        capture.release()
        detector.close()
        head.close()
        if monitor.thread.is_alive():
            monitor.close()


if __name__ == "__main__":
    main()
