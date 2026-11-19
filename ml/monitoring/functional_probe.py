"""Bounded real prerecorded-video probe; never an accuracy benchmark."""

import argparse
import json
import os
import time
from pathlib import Path

os.environ.setdefault("YOLO_AUTOINSTALL", "false")
os.environ.setdefault(
    "YOLO_CONFIG_DIR", str(Path(".local_ai_staging/sania_surveillance/settings").resolve())
)

import cv2  # noqa: E402
import numpy as np  # noqa: E402
import psutil  # noqa: E402
import torch  # noqa: E402

from monitoring.sania import SaniaPhoneDetector  # noqa: E402


def run(checkpoint, video, device, output, task="phone"):
    torch.set_num_threads(2)
    if device == "cuda:0":
        if not torch.cuda.is_available():
            raise RuntimeError("Requested GPU is unavailable")
        torch.cuda.set_per_process_memory_fraction(0.5, 0)
        torch.cuda.reset_peak_memory_stats()
    start = time.perf_counter()
    if task == "person":
        from monitoring.person import CocoPersonDetector

        detector = CocoPersonDetector(checkpoint, device=device)
    else:
        detector = SaniaPhoneDetector(checkpoint, device=device)
    load_seconds = time.perf_counter() - start
    cap = cv2.VideoCapture(str(video))
    if not cap.isOpened():
        raise ValueError("Reference video cannot open")
    latencies, frames = [], []
    deadline = time.monotonic() + 120
    try:
        count = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
        for index in np.linspace(0, max(0, count - 1), 12, dtype=int):
            if time.monotonic() > deadline:
                raise TimeoutError("Bounded video probe exceeded two minutes")
            cap.set(cv2.CAP_PROP_POS_FRAMES, int(index))
            ok, bgr = cap.read()
            if not ok:
                raise ValueError("Reference frame decode failed")
            tick = time.perf_counter()
            boxes = detector.detect(cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB))
            if device == "cuda:0":
                torch.cuda.synchronize()
            latencies.append(time.perf_counter() - tick)
            frames.append({"frame_index": int(index), "detections": boxes})
    finally:
        cap.release()
    warm = latencies[1:]
    report = {
        "status": "FUNCTIONAL_TEST_PASSED",
        "device": device,
        "gpu_execution": device == "cuda:0",
        "model": detector.metadata,
        "video": str(video),
        "ground_truth": None,
        "independent": False,
        "precision": None,
        "recall": None,
        "f1": None,
        "acceptance_status": "INSUFFICIENT_EVALUATION_DATA",
        "experimental_enabled": False,
        "load_seconds": load_seconds,
        "latencies_seconds": latencies,
        "warm_fps": len(warm) / sum(warm),
        "warm_p50_seconds": float(np.percentile(warm, 50)),
        "warm_p95_seconds": float(np.percentile(warm, 95)),
        "rss_bytes_at_completion": psutil.Process().memory_info().rss,
        "peak_gpu_allocated_bytes": torch.cuda.max_memory_allocated()
        if device == "cuda:0"
        else None,
        "frames": frames,
    }
    output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({k: v for k, v in report.items() if k not in {"frames", "latencies_seconds"}}))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--checkpoint", type=Path, required=True)
    p.add_argument("--video", type=Path, required=True)
    p.add_argument("--device", choices=("cpu", "cuda:0"), required=True)
    p.add_argument("--output", type=Path, required=True)
    p.add_argument("--task", choices=("phone", "person"), default="phone")
    a = p.parse_args()
    run(a.checkpoint, a.video, a.device, a.output, a.task)
