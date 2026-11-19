"""Check frozen CUDA export on nontrivial public/seeded inputs; no model changes."""

import hashlib
import json

import cv2
import numpy as np
import torch
from bootstrap import ROOT

from neuroproctor_face.detection import YuNetDetector


def main():
    folder = ROOT / "reports/independent-v1"
    spec = json.loads((folder / "gpu-benchmark.json").read_text())["export"]
    path = ROOT / spec["path"]
    if hashlib.sha256(path.read_bytes()).hexdigest() != spec["sha256"]:
        raise ValueError("Export hash changed")
    torch.set_num_threads(2)
    torch.cuda.set_per_process_memory_fraction(0.25)
    model = YuNetDetector(ROOT / ".local/yunet.onnx", input_size=spec["input_size"], compiled=True)
    loaded = torch.jit.load(str(path), map_location="cuda").eval()
    plan = json.loads((folder / "pointing04-selection.json").read_text())
    reference = next(
        r
        for r in plan["records"]
        if r["subject"] == 1 and r["pan_right_degrees"] == r["tilt_up_degrees"] == 0
    )
    image = cv2.imread(str(ROOT / ".local/independent-v1" / reference["relative_path"]))
    size = spec["input_size"]
    scale = min(size / image.shape[1], size / image.shape[0])
    width, height = round(image.shape[1] * scale), round(image.shape[0] * scale)
    left, top = (size - width) // 2, (size - height) // 2
    public = np.zeros((size, size, 3), np.uint8)
    public[top : top + height, left : left + width] = cv2.resize(image, (width, height))
    values = [
        public.transpose(2, 0, 1)[None].astype(np.float32),
        np.random.default_rng(20261030).uniform(0, 255, (1, 3, size, size)).astype(np.float32),
    ]
    errors = []
    with torch.inference_mode():
        for value in values:
            tensor = torch.from_numpy(np.ascontiguousarray(value)).cuda()
            expected, actual = model.model(tensor), loaded(tensor)
            errors.append(
                max(float((a - b).abs().max()) for a, b in zip(expected, actual, strict=True))
            )
    model.close()
    assert max(errors) < 1e-5
    result = {
        "export_sha256": spec["sha256"],
        "inputs": [reference["id"], "seeded-uniform-0-255"],
        "max_absolute_head_errors": errors,
        "actual_device": "cuda",
        "qualification_implied": False,
    }
    (folder / "export-parity.json").write_text(
        json.dumps(result, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps(result))


if __name__ == "__main__":
    main()
