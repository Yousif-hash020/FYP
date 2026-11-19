"""Second and last gaze candidate this pass; author's native crop preprocessing."""

import importlib.util
import time

import cv2
import numpy as np
import torch
from evaluate import Monitor, stats
from evaluate_gaze_landmarks_v2 import direction
from evaluate_normalized_gaze import measured
from optimization2 import LOCAL, OUT, ROOT, V2, read, save, sha
from torchvision import transforms

from neuroproctor_face.detection import validate_rgb
from neuroproctor_face.learned import ResearchNetwork
from neuroproctor_face.scrfd import SCRFDDetector


class Gaze360ResNet18(ResearchNetwork):
    def __init__(self, *, device="cuda"):
        artifact = read(LOCAL / "gaze2-artifact.json")
        path = LOCAL / artifact["path"]
        if device not in {"cpu", "cuda"} or sha(path) != artifact["sha256"]:
            raise ValueError("Invalid model device/artifact")
        spec = importlib.util.spec_from_file_location(
            "gaze2_author", LOCAL / "gaze2-source/models/resnet.py"
        )
        author = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(author)
        self.model = author.resnet18(pretrained=False, num_classes=90)
        self.model.load_state_dict(
            torch.load(path, map_location="cpu", weights_only=True), strict=True
        )
        self.model_id = "gaze360-resnet18-author:" + artifact["sha256"]
        self.device = device if device != "cuda" or torch.cuda.is_available() else "cpu"
        self.fallbacks = int(self.device != device)
        self.model.eval().to(self.device)
        self.transform = transforms.Compose(
            [
                transforms.ToPILImage(),
                transforms.Resize(448),
                transforms.ToTensor(),
                transforms.Normalize([0.485, 0.456, 0.406], [0.229, 0.224, 0.225]),
            ]
        )

    def estimate(self, rgb, box):
        validate_rgb(rgb)
        box = np.asarray(box, float)
        if box.shape != (4,) or not np.isfinite(box).all():
            return None
        x1, y1, x2, y2 = box.astype(int)
        x1, x2 = np.clip([x1, x2], 0, rgb.shape[1])
        y1, y2 = np.clip([y1, y2], 0, rgb.shape[0])
        crop = rgb[y1:y2, x1:x2]
        if min(crop.shape[:2]) < 32 or crop.std() < 8 or not 25 <= crop.mean() <= 235:
            return None
        heads = self.forward(self.transform(np.ascontiguousarray(crop))[None])
        result = np.array(
            [
                float((torch.softmax(h, dim=1) * torch.arange(90, device=h.device)).sum().item())
                * 4
                - 180
                for h in heads
            ]
        )
        return -result if result.shape == (2,) and np.isfinite(result).all() else None

    @staticmethod
    def direction(angles):
        if angles is not None:
            values = np.asarray(angles, float)
            if values.shape != (2,) or not np.isfinite(values).all():
                return "UNKNOWN"
        return direction(angles)


def main():
    if (OUT / "gaze360-development.json").exists():
        raise ValueError("Preserve candidate evaluation")
    rows = [
        r
        for r in read(ROOT / "reports/independent-v2/mpiiface-selection.json")["records"]
        if r["split"] == "development"
    ]
    files = {r["id"]: r for r in read(ROOT / "reports/independent-v2/mpiiface-files.json")}
    save(
        "gaze360-development-protocol.json",
        {
            "artifact": read(LOCAL / "gaze2-artifact.json"),
            "data": "Same60 development images, p02/p03; no final images",
            "crop": (
                "Raw RGB detector bbox, integer edges, author aspect-preserving "
                "Resize448/ImageNet normalization; no square224 stretch"
            ),
            "axes": "Analytic yaw/pitch signs negative, fixed10deg; no sign or threshold fit",
            "unknown_policy": (
                "Invalid/small/dark/flat crop returnsNone/UNKNOWN; no independent "
                "UNKNOWN-labeled cohort"
            ),
            "selection": (
                "Compare same development macroF1; freeze only if material cross-person improvement"
            ),
            "application_enabled": False,
        },
    )
    if torch.cuda.mem_get_info()[0] < 1024**3:
        raise RuntimeError("GPU busy")
    torch.cuda.set_per_process_memory_fraction(0.45)
    torch.set_num_threads(2)
    cv2.setNumThreads(2)
    torch.cuda.reset_peak_memory_stats()
    monitor = Monitor()
    detector = SCRFDDetector(V2 / "scrfd-10g.onnx", input_size=640, threshold=0.3)
    model = Gaze360ResNet18()
    records, latency = [], []
    try:
        for row in rows:
            path = V2 / files[row["id"]]["path"]
            assert sha(path) == files[row["id"]]["sha256"]
            rgb = cv2.cvtColor(cv2.imread(str(path)), cv2.COLOR_BGR2RGB)
            tick = time.perf_counter()
            faces = detector.detect(rgb)
            angles = model.estimate(rgb, faces[0]["bbox"]) if len(faces) == 1 else None
            latency.append((time.perf_counter() - tick) * 1000)
            vector = np.subtract(row["target_camera_xyz"], row["face_center_camera_xyz"])
            truth = np.degrees(
                [
                    np.arctan2(vector[0], -vector[2]),
                    np.arctan2(vector[1], np.hypot(vector[0], vector[2])),
                ]
            )
            records.append(
                {
                    "id": row["id"],
                    "subject": row["subject"],
                    "truth_angles": truth.tolist(),
                    "truth_direction": direction(truth),
                    "camera_angles": None if angles is None else angles.tolist(),
                }
            )
        metrics = measured(records, "camera_angles")
        save(
            "gaze360-development.json",
            {
                "metrics": metrics,
                "per_subject": {
                    s: measured([r for r in records if r["subject"] == s], "camera_angles")
                    for s in ["p02", "p03"]
                },
                "records": records,
                "latency_detector_plus_gaze": stats(latency),
                "resources": monitor.close(),
                "peak_torch_allocated_bytes": torch.cuda.max_memory_allocated(),
                "device": model.device,
                "fallbacks": model.fallbacks,
                "application_enabled": False,
            },
        )
        print(
            {
                "macro_F1": metrics["macro_f1_supported_classes"],
                "MAE": metrics["angle_MAE_available"],
                "FPS": stats(latency)["fps_inverse_mean"],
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
