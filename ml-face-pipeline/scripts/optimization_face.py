"""One tiled-detector correction on development data; cached weights only."""

import time

import cv2
import numpy as np
import torch
from evaluate import Monitor, stats
from optimization_head import OUT, ROOT, V2, read, save

from neuroproctor_face.accuracy import detection_metrics
from neuroproctor_face.detection import validate_rgb
from neuroproctor_face.scrfd import SCRFDDetector


class TiledDetector:
    def __init__(self, threshold=0.05):
        self.backend = SCRFDDetector(
            V2 / "scrfd-10g.onnx", input_size=640, threshold=threshold, maximum_detections=512
        )
        self.model_id = self.backend.model_id + ":full-plus-2x2-overlap20"

    @property
    def device(self):
        return self.backend.device

    def detect(self, rgb):
        validate_rgb(rgb)
        h, w = rgb.shape[:2]
        tw, th = round(w * 0.6), round(h * 0.6)
        candidates = list(self.backend.detect(rgb))
        for x, y in [(0, 0), (w - tw, 0), (0, h - th), (w - tw, h - th)]:
            if min(tw, th) < 32:
                continue
            for p in self.backend.detect(np.ascontiguousarray(rgb[y : y + th, x : x + tw])):
                b = np.asarray(p["bbox"], float)
                # Reject boxes clipped by an internal tile boundary; overlapping
                # views/full frame preserve complete candidates.
                if (
                    (x > 0 and b[0] < 2)
                    or (y > 0 and b[1] < 2)
                    or (x + tw < w and b[2] > tw - 2)
                    or (y + th < h and b[3] > th - 2)
                ):
                    continue
                candidates.append(
                    {
                        "bbox": (b + [x, y, x, y]).tolist(),
                        "keypoints": (np.asarray(p["keypoints"]) + [x, y]).tolist(),
                        "confidence": p["confidence"],
                    }
                )
        if not candidates:
            return []
        boxes = [
            p["bbox"][:2] + [p["bbox"][2] - p["bbox"][0], p["bbox"][3] - p["bbox"][1]]
            for p in candidates
        ]
        indices = cv2.dnn.NMSBoxes(
            boxes, [p["confidence"] for p in candidates], self.backend.threshold, 0.4, top_k=5000
        )
        return sorted(
            [candidates[i] for i in np.asarray(indices).reshape(-1)], key=lambda p: -p["confidence"]
        )[:512]

    def close(self):
        self.backend.close()


def main():
    if (OUT / "face-tiling-development.json").exists():
        raise ValueError("Preserve experiment")
    torch.set_num_threads(2)
    cv2.setNumThreads(2)
    torch.cuda.set_per_process_memory_fraction(0.45)
    plan = read(ROOT / "reports/independent-v2/wider-selection.json")
    files = {r["id"]: r for r in read(ROOT / "reports/independent-v2/wider-files.json")}
    rows = [r for r in plan["records"] if r["split"] == "development"]
    truth = {}
    for r in rows:
        valid, ignore = [], []
        for b in r["boxes_xywh_attributes"]:
            x, y, w, h = b[:4]
            if min(w, h) > 0:
                (ignore if b[7] else valid).append([x, y, x + w, y + h])
        truth[r["id"]] = {"valid": valid, "ignore": ignore}
    model = TiledDetector()
    monitor = Monitor()
    predictions = {}
    timings = []
    for r in rows:
        rgb = cv2.cvtColor(cv2.imread(str(V2 / files[r["id"]]["path"])), cv2.COLOR_BGR2RGB)
        tick = time.perf_counter()
        predictions[r["id"]] = model.detect(rgb)
        timings.append((time.perf_counter() - tick) * 1000)
    metrics = {str(t): detection_metrics(truth, predictions, threshold=t) for t in [0.3, 0.5, 0.7]}
    save(
        "face-tiling-development.json",
        {
            "profiles": {"tiled640": metrics},
            "latency": stats(timings),
            "actual_device": model.device,
            "peak_torch_allocated_bytes": torch.cuda.max_memory_allocated(),
            "resources": monitor.close(),
            "final_opened": False,
        },
    )
    print({t: m["f1"] for t, m in metrics.items()}, flush=True)
    model.close()


if __name__ == "__main__":
    main()
