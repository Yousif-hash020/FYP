"""Two evidence-motivated larger SCRFD profiles; development only."""

import argparse
import json
import time

import cv2
import torch
from audit_small_faces import development, truth_for
from evaluate import Monitor, stats
from optimization3 import LOCAL, OUT, V2, checkpoint, save, sha

from neuroproctor_face.accuracy import detection_metrics
from neuroproctor_face.scrfd import SCRFDDetector


class ResolutionSCRFD(SCRFDDetector):
    def __init__(self, size, *, threshold=0.05, device="cuda"):
        if size not in {1280, 1536}:
            raise ValueError("Only bounded new static research profiles")
        super().__init__(
            V2 / "scrfd-10g.onnx",
            input_size=640,
            threshold=threshold,
            maximum_detections=512,
            device=device,
            compiled=False,
            allow_cpu_fallback=False,
        )
        self.size = size
        with torch.inference_mode():
            self.model = torch.jit.trace(
                self.model, torch.zeros((1, 3, size, size), device=self.device)
            ).eval()


def main(size):
    if (OUT / f"face-development-{size}.json").exists():
        raise ValueError("Do not rerun completed resolution experiment")
    torch.set_num_threads(2)
    cv2.setNumThreads(2)
    torch.backends.cudnn.allow_tf32 = False
    if torch.cuda.mem_get_info()[0] < 1800 * 1024**2:
        raise RuntimeError("GPU busy; no other process interrupted")
    torch.cuda.set_per_process_memory_fraction(0.45)
    torch.cuda.reset_peak_memory_stats()
    rows, files = development()
    # A bounded hard-development smoke precedes full evaluation.
    rows.sort(
        key=lambda r: -sum(0 < min(b[2:4]) < 16 and not b[7] for b in r["boxes_xywh_attributes"])
    )
    monitor = Monitor()
    began = time.perf_counter()
    model = ResolutionSCRFD(size)
    startup = (time.perf_counter() - began) * 1000
    predictions, latency, errors = {}, [], []
    try:
        for index, row in enumerate(rows):
            path = V2 / files[row["id"]]["path"]
            assert sha(path) == files[row["id"]]["sha256"]
            rgb = cv2.cvtColor(cv2.imread(str(path)), cv2.COLOR_BGR2RGB)
            tick = time.perf_counter()
            try:
                predictions[row["id"]] = model.detect(rgb)
            except (ValueError, RuntimeError, cv2.error) as error:
                predictions[row["id"]] = []
                errors.append(
                    {"id": row["id"], "type": type(error).__name__, "counted_as_misses": True}
                )
            latency.append((time.perf_counter() - tick) * 1000)
            if index == 2:
                smoke = detection_metrics(
                    truth_for(rows[:3]),
                    {r["id"]: predictions[r["id"]] for r in rows[:3]},
                    threshold=0.35,
                )
                save(
                    f"face-smoke-{size}.json",
                    {
                        "metrics": smoke,
                        "actual_device": model.device,
                        "peak_torch_allocated_bytes": torch.cuda.max_memory_allocated(),
                        "latency": stats(latency),
                    },
                )
                if smoke["recall"] < 0.4 or errors:
                    raise RuntimeError("Reject weak or unstable hard-development smoke")
        metrics = {
            str(t): detection_metrics(truth_for(rows), predictions, threshold=t)
            for t in [0.25, 0.3, 0.35, 0.4, 0.45, 0.5]
        }
        best = max(metrics, key=lambda t: metrics[t]["f1"])
        (LOCAL / f"face-development-{size}-predictions.json").write_text(
            json.dumps(predictions), encoding="utf-8"
        )
        result = {
            "input_size": size,
            "metrics": metrics,
            "best_threshold": float(best),
            "best_F1": metrics[best]["f1"],
            "startup_ms": startup,
            "latency": stats(latency),
            "resources": monitor.close(),
            "peak_torch_allocated_bytes": torch.cuda.max_memory_allocated(),
            "actual_device": model.device,
            "errors_counted_as_misses": errors,
            "weights_reused": True,
            "final_opened": False,
        }
        save(f"face-development-{size}.json", result)
        checkpoint(
            {
                "id": f"F_RES_{size}",
                "status": "COMPLETE_DEVELOPMENT",
                "best_F1": result["best_F1"],
                "threshold": float(best),
                "latency": result["latency"],
                "peak_torch_allocated_bytes": result["peak_torch_allocated_bytes"],
                "evidence": f"optimization-pass-03/face-development-{size}.json",
            },
            (
                "Compare both bounded resolution profiles on development; freeze one "
                "only if useful before any new independent final selection."
            ),
        )
        print(
            {
                "size": size,
                "best_F1": result["best_F1"],
                "threshold": best,
                "FPS": result["latency"]["fps_inverse_mean"],
                "peak_MiB": result["peak_torch_allocated_bytes"] / 1024**2,
            },
            flush=True,
        )
    finally:
        model.close()
        if monitor.thread.is_alive():
            monitor.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("size", type=int, choices=[1280, 1536])
    main(parser.parse_args().size)
