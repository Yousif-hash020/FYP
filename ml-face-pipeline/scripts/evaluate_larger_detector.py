"""One development-only 960px follow-up to measured small-face recall weakness."""

import hashlib
import json
import time

import cv2
import torch
from bootstrap import ROOT
from evaluate import stats
from evaluate_independent import LOCAL, REPORT, audited_wider, save

from neuroproctor_face.accuracy import detection_metrics
from neuroproctor_face.detection import YuNetDetector


def main():
    output = REPORT / "wider-development-960.json"
    if output.exists() or (REPORT / "wider-holdout.json").exists():
        raise ValueError("Preserve evidence and do not tune on a held-out result")
    if not torch.cuda.is_available() or torch.cuda.mem_get_info()[0] < 512 * 1024**2:
        raise RuntimeError("GPU busy or unavailable")
    torch.cuda.set_per_process_memory_fraction(0.25)
    torch.set_num_threads(2)
    cv2.setNumThreads(2)
    plan, files, blocked = audited_wider()
    rows = [
        row for row in plan["records"] if row["split"] == "development" and row["id"] not in blocked
    ]
    truth = {}
    for row in rows:
        valid, ignore = [], []
        for b in row["boxes_xywh_attributes"]:
            if min(b[2:4]) > 0:
                (ignore if b[7] else valid).append([b[0], b[1], b[0] + b[2], b[1] + b[3]])
        truth[row["id"]] = {"valid": valid, "ignore": ignore}
    torch.cuda.reset_peak_memory_stats()
    detector = YuNetDetector(
        ROOT / ".local/yunet.onnx", input_size=960, threshold=0.05, compiled=True
    )
    predictions, latency = {}, []
    for row in rows:
        rgb = cv2.cvtColor(
            cv2.imread(str(LOCAL / files[row["id"]]["relative_path"])), cv2.COLOR_BGR2RGB
        )
        tick = time.perf_counter()
        predictions[row["id"]] = detector.detect(rgb)
        latency.append((time.perf_counter() - tick) * 1000)
    metrics = {str(t): detection_metrics(truth, predictions, threshold=t) for t in [0.3, 0.5, 0.7]}
    result = {
        "split": "development",
        "input_size": 960,
        "reason": "Measured 320/640 weakness on small annotated faces",
        "thresholds": metrics,
        "latency": stats(latency),
        "actual_device": detector.device,
        "peak_torch_allocated_bytes": torch.cuda.max_memory_allocated(),
        "cuda_fallbacks": detector.fallbacks,
        "selection_sha256": hashlib.sha256(
            (REPORT / "wider-selection.json").read_bytes()
        ).hexdigest(),
    }
    save(output.name, result)
    (LOCAL / "wider-development-960-predictions.json").write_text(
        json.dumps(predictions), encoding="utf-8"
    )
    choice_path = REPORT / "face-choice.json"
    choice = json.loads(choice_path.read_text())
    save("face-choice-r1.json", choice)
    threshold = max(metrics, key=lambda key: metrics[key]["f1"])
    if metrics[threshold]["f1"] > choice["development_f1"]:
        choice.update(
            input_size=960,
            threshold=float(threshold),
            development_f1=metrics[threshold]["f1"],
            development_report=output.name,
            selection=(
                "Development-only 960px follow-up after small-face failures; "
                "final holdout still unopened"
            ),
        )
    save("face-choice.json", choice)
    detector.close()
    print(
        json.dumps({"f1": {k: v["f1"] for k, v in metrics.items()}, "frozen_choice": choice}),
        flush=True,
    )


if __name__ == "__main__":
    main()
