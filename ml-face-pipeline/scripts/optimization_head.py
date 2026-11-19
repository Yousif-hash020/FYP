"""Bounded head development experiments; never opens v1/v2 final images."""

import json
import time

import cv2
import torch
from bootstrap import ROOT
from evaluate import Monitor, stats
from evaluate_head_v2 import score
from PIL import Image
from torchvision import transforms

from neuroproctor_face.learned import LearnedHeadPose, euler_angles, face_crop
from neuroproctor_face.scrfd import SCRFDDetector

OUT = ROOT / "reports/optimization-pass-01"
LOCAL = ROOT / ".local/optimization-pass-01"
V2 = ROOT / ".local/independent-v2"


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def save(name, data):
    path = OUT / name
    if path.exists():
        raise ValueError("Preserve development evidence")
    path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")


def development_rows():
    one = read(ROOT / "reports/independent-v1/pointing04-selection.json")["records"]
    two = read(ROOT / "reports/independent-v2/pointing-selection.json")["records"]
    rows = [
        {
            "id": r["id"],
            "subject": r["subject"],
            "tilt": r["tilt_up_degrees"],
            "pan": r["pan_right_degrees"],
            "path": str(ROOT / ".local/independent-v1" / r["relative_path"]),
        }
        for r in one
        if r["split"] == "development"
    ]
    rows.extend({**r, "path": str(V2 / r["path"])} for r in two if r["split"] == "development")
    assert {r["subject"] for r in rows} == {1, 2, 3, 4, 5, 6}
    return rows


def main():
    if (OUT / "head-preprocessing-development.json").exists():
        raise ValueError("Do not repeat an unchanged experiment")
    torch.set_num_threads(2)
    cv2.setNumThreads(2)
    if torch.cuda.mem_get_info()[0] < 1024**3:
        raise RuntimeError("GPU busy")
    torch.cuda.set_per_process_memory_fraction(0.45)
    rows = development_rows()
    cache = LOCAL / "head-development-boxes.json"
    if not cache.exists():
        detector = SCRFDDetector(V2 / "scrfd-10g.onnx", threshold=0.3)
        boxes = {}
        for row in rows:
            rgb = cv2.cvtColor(cv2.imread(row["path"]), cv2.COLOR_BGR2RGB)
            faces = detector.detect(rgb)
            boxes[row["id"]] = faces[0]["bbox"] if len(faces) == 1 else None
        detector.close()
        cache.write_text(json.dumps(boxes), encoding="utf-8")
    boxes = read(cache)
    # Published alternatives, not an arbitrary resize sweep.
    profiles = [
        ("api224", 224, True),
        ("author_test256", 256, True),
        ("linked_demo244", 244, False),
    ]
    model = LearnedHeadPose(V2 / "6drepnet-hf.pth", margin=0.15)
    monitor = Monitor()
    reports = []
    for name, size, normalize in profiles:
        transform = (
            [transforms.Resize(size), transforms.CenterCrop(224)]
            if normalize
            else [transforms.Resize((size, size))]
        )
        transform += [transforms.ToTensor()]
        if normalize:
            transform += [transforms.Normalize([0.485, 0.456, 0.406], [0.229, 0.224, 0.225])]
        transform = transforms.Compose(transform)
        observed, timings = [], []
        for row in rows:
            rgb = cv2.cvtColor(cv2.imread(row["path"]), cv2.COLOR_BGR2RGB)
            box = boxes[row["id"]]
            tick = time.perf_counter()
            crop = None if box is None else face_crop(rgb, box, 0.15)
            angles = (
                None
                if crop is None
                else euler_angles(
                    model.forward(transform(Image.fromarray(crop))[None])[0].cpu().numpy()
                )
            )
            observed.append({**row, "angles": None if angles is None else angles.tolist()})
            timings.append((time.perf_counter() - tick) * 1000)
        fixed = {
            "axis_signs": [-1, 1, 1],
            "thresholds": {"yaw_threshold": 20, "pitch_threshold": 10, "roll_threshold": 20},
        }
        baseline = score(observed, fixed)
        candidates = []
        for yaw in [15, 20, 25]:
            for pitch in [5, 10, 15, 20]:
                config = {
                    "axis_signs": [-1, 1, 1],
                    "thresholds": {
                        "yaw_threshold": yaw,
                        "pitch_threshold": pitch,
                        "roll_threshold": 20,
                    },
                }
                result = score(observed, config)
                candidates.append(
                    {
                        "configuration": config,
                        "macro_F1": result["metrics"]["macro_f1_supported_classes"],
                    }
                )
        selected = max(candidates, key=lambda c: c["macro_F1"])
        report = {
            "profile": name,
            "resize": size,
            "normalize": normalize,
            "margin": 0.15,
            "fixed_threshold_metrics": baseline["metrics"],
            "validation_best": selected,
            "latency": stats(timings),
            "raw_records": observed,
            "device": model.device,
            "fallbacks": model.fallbacks,
            "peak_torch_allocated_bytes": torch.cuda.max_memory_allocated(),
        }
        reports.append(report)
        print(
            json.dumps(
                {
                    "profile": name,
                    "fixed_F1": baseline["metrics"]["macro_f1_supported_classes"],
                    "validation_best": selected,
                }
            ),
            flush=True,
        )
    model.close()
    save(
        "head-preprocessing-development.json",
        {
            "subjects": [1, 2, 3, 4, 5, 6],
            "images": len(rows),
            "development_only": True,
            "final_opened": False,
            "results": reports,
            "resources": monitor.close(),
        },
    )


if __name__ == "__main__":
    main()
