"""Publisher ResNet50 checkpoint comparison on the same development identities."""

import time

import cv2
import torch
from evaluate import Monitor, stats
from evaluate_head_v2 import score
from optimization_head import LOCAL, OUT, development_rows, read, save
from PIL import Image
from torch import nn
from torchvision import transforms
from torchvision.models.resnet import Bottleneck, ResNet

from neuroproctor_face.learned import ResearchNetwork, euler_angles, face_crop, rotation_6d

SHA = "f4af3f74ed7dc4919c8db0af8911731c93b7780df44a268a561b45ab8265a536"


class Network(ResNet):
    def __init__(self):
        super().__init__(Bottleneck, [3, 4, 6, 3])
        self.avgpool = nn.AvgPool2d(7)
        self.fc = nn.Identity()
        self.linear_reg = nn.Linear(2048, 6)

    def forward(self, x):
        return rotation_6d(self.linear_reg(self._forward_impl(x)))


def main():
    if (OUT / "head360-development.json").exists():
        raise ValueError("Do not repeat unchanged comparison")
    torch.set_num_threads(2)
    cv2.setNumThreads(2)
    torch.cuda.set_per_process_memory_fraction(0.45)
    model = ResearchNetwork()
    started = time.perf_counter()
    model._setup(Network(), LOCAL / "6drepnet360.pth", SHA, 94395273, "cuda")
    startup = (time.perf_counter() - started) * 1000
    rows = development_rows()
    boxes = read(LOCAL / "head-development-boxes.json")
    transform = transforms.Compose(
        [
            transforms.Resize(256),
            transforms.CenterCrop(224),
            transforms.ToTensor(),
            transforms.Normalize([0.485, 0.456, 0.406], [0.229, 0.224, 0.225]),
        ]
    )
    monitor = Monitor()
    observed, timings = [], []
    for row in rows:
        rgb = cv2.cvtColor(cv2.imread(row["path"]), cv2.COLOR_BGR2RGB)
        box = boxes[row["id"]]
        crop = None if box is None else face_crop(rgb, box, 0.15)
        tick = time.perf_counter()
        angles = (
            None
            if crop is None
            else euler_angles(
                model.forward(transform(Image.fromarray(crop))[None])[0].cpu().numpy()
            )
        )
        timings.append((time.perf_counter() - tick) * 1000)
        observed.append({**row, "angles": None if angles is None else angles.tolist()})
    candidates = []
    for pitch_sign in [-1, 1]:
        for yaw_sign in [-1, 1]:
            for yaw in [15, 20, 25]:
                for pitch in [5, 10, 15, 20]:
                    config = {
                        "axis_signs": [pitch_sign, yaw_sign, 1],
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
    chosen = max(candidates, key=lambda c: c["macro_F1"])
    result = score(observed, chosen["configuration"])
    save(
        "head360-development.json",
        {
            "model": "6DRepNet360_300W_LP",
            "sha256": SHA,
            "resize_shorter": 256,
            "margin": 0.15,
            "subjects": [1, 2, 3, 4, 5, 6],
            "validation_best": chosen,
            "metrics": result["metrics"],
            "raw_records": observed,
            "latency": stats(timings),
            "startup_ms": startup,
            "device": model.device,
            "peak_torch_allocated_bytes": torch.cuda.max_memory_allocated(),
            "resources": monitor.close(),
            "final_opened": False,
        },
    )
    model.close()
    print(chosen, flush=True)


if __name__ == "__main__":
    main()
