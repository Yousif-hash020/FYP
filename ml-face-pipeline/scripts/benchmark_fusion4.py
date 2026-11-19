"""Measure the previously unbenchmarked fusion; one frozen conditional rule."""

import time

import cv2
import numpy as np
import torch
from audit_small_faces import development, truth_for
from compare_scale_fusion import fuse
from evaluate import Monitor, stats
from evaluate_resolution_resume import ResolutionSCRFD
from qualification4 import DATA, V2, checkpoint, need_detail, read, save, sha

from neuroproctor_face.accuracy import detection_metrics
from neuroproctor_face.scrfd import SCRFDDetector


def main():
    rows, files = development()
    base_cache = read(V2 / "face-development-scrfd-960-512-predictions.json")
    detail_cache = read(DATA / "face-development-1536-predictions.json")
    predictions = {
        r["id"]: fuse(base_cache[r["id"]], detail_cache[r["id"]], "switch")
        if need_detail(base_cache[r["id"]])
        else base_cache[r["id"]]
        for r in rows
    }
    metrics = detection_metrics(truth_for(rows), predictions, threshold=0.35)
    save(
        "face-conditional-development.json",
        {
            "images": len(rows),
            "detail_calls": sum(need_detail(base_cache[r["id"]]) for r in rows),
            "metrics": metrics,
            "threshold": 0.35,
            "final_opened": False,
            "configuration_selected_using_development_only": True,
        },
    )
    if torch.cuda.mem_get_info()[0] < 2100 * 1024**2:
        raise RuntimeError("GPU busy; preserve other applications")
    torch.cuda.set_per_process_memory_fraction(0.45)
    torch.set_num_threads(2)
    cv2.setNumThreads(2)
    # Same24 development inputs for allthree; diverse density, no GT-conditioned timing.
    ordered = sorted(rows, key=lambda r: (len(base_cache[r["id"]]), r["id"]))
    subset = [ordered[int(i)] for i in np.linspace(0, len(rows) - 1, 24)]
    images = []
    for row in subset:
        path = V2 / files[row["id"]]["path"]
        assert sha(path) == files[row["id"]]["sha256"]
        images.append(cv2.cvtColor(cv2.imread(str(path)), cv2.COLOR_BGR2RGB))
    base = SCRFDDetector(
        V2 / "scrfd-10g.onnx",
        input_size=960,
        threshold=0.05,
        maximum_detections=512,
        allow_cpu_fallback=False,
    )
    detail = ResolutionSCRFD(1536)
    results = {}
    try:
        for mode in ["baseline960", "full_scale_switch", "conditional_scale_switch"]:

            def run(image, mode=mode):
                first = base.detect(image)
                active = mode == "full_scale_switch" or (
                    mode == "conditional_scale_switch" and need_detail(first)
                )
                return (fuse(first, detail.detect(image), "switch") if active else first), active

            for image in images[:2]:
                run(image)
            torch.cuda.synchronize()
            torch.cuda.reset_peak_memory_stats()
            monitor = Monitor()
            latency, detail_calls, outputs = [], 0, []
            try:
                for row, image in zip(subset, images, strict=True):
                    tick = time.perf_counter()
                    faces, active = run(image)
                    torch.cuda.synchronize()
                    latency.append((time.perf_counter() - tick) * 1000)
                    detail_calls += active
                    outputs.append({"id": row["id"], "faces": len(faces), "detail": active})
                results[mode] = {
                    "latency": stats(latency),
                    "resources": monitor.close(),
                    "peak_torch_allocated_bytes": torch.cuda.max_memory_allocated(),
                    "actual_devices": [base.device, detail.device],
                    "detail_calls": detail_calls,
                    "outputs": outputs,
                }
            finally:
                if monitor.thread.is_alive():
                    monitor.close()
        save(
            "face-fusion-matched-runtime.json",
            {
                "results": results,
                "matched_images": 24,
                "two_warmup_calls_per_profile": True,
                "scope": (
                    "Detector-only still images with both graphs resident; no "
                    "landmarks/head/session/30stream claim"
                ),
                "no_model_weights_changed": True,
            },
        )
        checkpoint(
            {
                "id": "F04_FUSION",
                "status": "MEASURED_DEVELOPMENT_ONLY",
                "conditional_F1": metrics["f1"],
                "FPS": {k: v["latency"]["fps_inverse_mean"] for k, v in results.items()},
            },
            (
                "Admit independent-source face data with rights/grouping checks; no final "
                "data selection from scores."
            ),
        )
        print(
            {
                "conditional_F1": metrics["f1"],
                "FPS": {k: v["latency"]["fps_inverse_mean"] for k, v in results.items()},
            },
            flush=True,
        )
    finally:
        base.close()
        detail.close()


if __name__ == "__main__":
    main()
