"""Separate SFace CPU/alignment and PAD CPU/CUDA timing on public reference media."""

import json
import time

import cv2
import numpy as np
import torch
from bootstrap import ROOT
from evaluate import stats

from neuroproctor_face.detection import YuNetDetector
from neuroproctor_face.identity import SFaceEmbedding
from neuroproctor_face.pad import MiniFASPad


def main():
    folder = ROOT / "reports/independent-v1"
    output = folder / "optional-module-benchmark.json"
    if output.exists():
        raise ValueError("Preserve optional module benchmark")
    torch.set_num_threads(2)
    cv2.setNumThreads(2)
    torch.cuda.set_per_process_memory_fraction(0.25)
    plan = json.loads((folder / "pointing04-selection.json").read_text())
    row = next(
        r
        for r in plan["records"]
        if r["subject"] == 1 and r["pan_right_degrees"] == r["tilt_up_degrees"] == 0
    )
    rgb = cv2.cvtColor(
        cv2.imread(str(ROOT / ".local/independent-v1" / row["relative_path"])), cv2.COLOR_BGR2RGB
    )
    detector = YuNetDetector(ROOT / ".local/yunet.onnx", device="opencv")
    face = detector.detect(rgb)[0]
    tick = time.perf_counter()
    model = SFaceEmbedding(ROOT / ".local/sface.onnx", detector)
    report = {
        "sface_startup_ms": (time.perf_counter() - tick) * 1000,
        "source_id": row["id"],
        "quality_or_security_accuracy_measured": False,
        "PAD": {},
    }
    x1, y1, x2, y2 = face["bbox"]
    packed = np.array(
        [x1, y1, x2 - x1, y2 - y1, *np.asarray(face["keypoints"]).ravel(), face["confidence"]],
        np.float32,
    )
    bgr = np.ascontiguousarray(rgb[:, :, ::-1])
    aligned = model.model.alignCrop(bgr, packed)
    for name, operation in [
        ("alignment_cpu", lambda: model.model.alignCrop(bgr, packed)),
        ("embedding_forward_cpu", lambda: model.model.feature(aligned)),
    ]:
        values = []
        for _ in range(22):
            tick = time.perf_counter()
            result = operation()
            values.append((time.perf_counter() - tick) * 1000)
            if name == "embedding_forward_cpu":
                result.fill(0)
        report[name] = stats(values[2:])
    for device in ["cpu", "cuda"]:
        torch.cuda.reset_peak_memory_stats()
        tick = time.perf_counter()
        pad = MiniFASPad(ROOT / ".local/minifas-v2.pth", device=device)
        startup = (time.perf_counter() - tick) * 1000
        values = []
        for _ in range(22):
            tick = time.perf_counter()
            result = pad.diagnose(rgb, face["bbox"])
            values.append((time.perf_counter() - tick) * 1000)
            assert result["decision"] is None and result["status"] == "UNQUALIFIED"
        report["PAD"][device] = {
            "actual_device": pad.device,
            "startup_ms": startup,
            "latency": stats(values[2:]),
            "peak_torch_allocated_bytes": torch.cuda.max_memory_allocated(),
            "classification_accuracy": None,
        }
        pad.close()
    output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report), flush=True)


if __name__ == "__main__":
    main()
