"""One frozen-config, previously untouched identity check; no population claim."""

import time

import cv2
import numpy as np
import torch
from evaluate import Monitor, stats
from evaluate_head_v2 import CLASSES, score
from optimization2 import LOCAL, OUT, V2, read, save, sha

from neuroproctor_face.evaluation import directional_metrics
from neuroproctor_face.learned import LearnedHeadPose
from neuroproctor_face.scrfd import SCRFDDetector


def main():
    if (OUT / "head-fresh.json").exists():
        raise ValueError("Do not rerun opened head final")
    plan = read(OUT / "head-protocol.json")
    rows = read(OUT / "head-selection.json")["records"]
    if torch.cuda.mem_get_info()[0] < 1024**3:
        raise RuntimeError("GPU busy")
    torch.cuda.set_per_process_memory_fraction(0.45)
    torch.set_num_threads(2)
    cv2.setNumThreads(2)
    monitor = Monitor()
    torch.cuda.reset_peak_memory_stats()
    detector = SCRFDDetector(V2 / "scrfd-10g.onnx", input_size=640, threshold=0.3)
    model = LearnedHeadPose(V2 / "6drepnet-hf.pth", margin=plan["config"]["margin"])
    observed, latency = [], []
    try:
        for row in rows:
            path = LOCAL / row["path"]
            assert sha(path) == row["sha256"]
            rgb = cv2.cvtColor(cv2.imread(str(path)), cv2.COLOR_BGR2RGB)
            tick = time.perf_counter()
            faces = detector.detect(rgb)
            angles = model.estimate(rgb, faces[0]["bbox"]) if len(faces) == 1 else None
            latency.append((time.perf_counter() - tick) * 1000)
            observed.append({**row, "angles": None if angles is None else angles.tolist()})
        by_series = {
            str(series): score([r for r in observed if r["series"] == series], plan["config"])
            for series in [1, 2]
        }
        records = [r for value in by_series.values() for r in value["records"]]
        truth, predicted = [r["reference"] for r in records], [r["predicted"] for r in records]
        metric = directional_metrics(truth, predicted, CLASSES)
        rng = np.random.default_rng(20261031)
        groups = [
            [i for i, v in enumerate(truth) if v == label] for label in CLASSES if label in truth
        ]
        boot = []
        for _ in range(2000):
            indexes = [int(i) for g in groups for i in rng.choice(g, len(g), replace=True)]
            boot.append(
                directional_metrics(
                    [truth[i] for i in indexes], [predicted[i] for i in indexes], CLASSES
                )["macro_f1_supported_classes"]
            )
        result = {
            "metrics": metric,
            "per_series": by_series,
            "conditional_pose_bootstrap95": np.quantile(boot, [0.025, 0.975]).tolist(),
            "population_identity_CI": None,
            "CI_limitation": (
                "One held-out identity; pose/class-stratified image bootstrap is "
                "descriptive, not an independent-identity population interval"
            ),
            "pitch_yaw_MAE_nominal": np.mean(
                [v["pitch_yaw_MAE_nominal"] for v in by_series.values()], axis=0
            ).tolist(),
            "angular_error_not_instrumented": True,
            "missing_truth_classes": [k for k in CLASSES if not metric["per_class"][k]["support"]],
            "references_excluded": 2,
            "subjects": 1,
            "images": len(rows),
            "latency_detector_plus_head": stats(latency),
            "resources": monitor.close(),
            "peak_torch_allocated_bytes": torch.cuda.max_memory_allocated(),
            "devices": {"detector": detector.device, "head": model.device},
            "point_target_met": metric["macro_f1_supported_classes"] >= 0.8,
            "qualified": False,
            "application_enabled": False,
            "reason": (
                "Onlyone fresh identity, nominal angle targets; no TILTED/UNKNOWN "
                "truth or labeled video"
            ),
        }
        save("head-fresh.json", result)
        print(
            {
                "macro_F1": metric["macro_f1_supported_classes"],
                "conditional_CI95": result["conditional_pose_bootstrap95"],
                "qualified": False,
            },
            flush=True,
        )
    finally:
        detector.close()
        model.close()
        if monitor.thread.is_alive():
            monitor.close()


if __name__ == "__main__":
    main()
