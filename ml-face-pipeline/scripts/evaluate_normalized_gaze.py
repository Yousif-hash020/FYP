"""Development-only normalized gaze comparison; no ground-truth geometry input."""

import time

import cv2
import numpy as np
import torch
from evaluate import Monitor, stats
from evaluate_gaze_landmarks_v2 import direction
from normalized_gaze import Calibration, MetricNormalizer, camera_angles
from optimization2 import LOCAL, OUT, ROOT, V2, read, save, sha
from safetensors.torch import load_file
from scipy.io import loadmat
from torchvision.models import resnet18

from neuroproctor_face.evaluation import directional_metrics
from neuroproctor_face.landmarks import FANLandmarks
from neuroproctor_face.learned import ResearchNetwork
from neuroproctor_face.scrfd import SCRFDDetector

CLASSES = ["LEFT", "RIGHT", "UP", "DOWN", "CENTER", "UNKNOWN"]


class NormalizedModel(ResearchNetwork):
    def __init__(self, *, device="cuda"):
        artifact = read(OUT / "gaze-artifact.json")
        path = LOCAL / artifact["path"]
        if sha(path) != artifact["sha256"] or device not in {"cpu", "cuda"}:
            raise ValueError("Invalid pinned research model")
        self.model = resnet18(weights=None, num_classes=2)
        self.model.load_state_dict(load_file(str(path)), strict=True)
        self.device = device if device != "cuda" or torch.cuda.is_available() else "cpu"
        self.fallbacks = int(self.device != device)
        self.model.eval().to(self.device)

    def predict(self, patch):
        if patch.shape != (224, 224, 3) or patch.dtype != np.uint8:
            raise ValueError("Normalized RGB224 image required")
        tensor = torch.from_numpy(patch.transpose(2, 0, 1).copy()).float() / 255
        tensor = (tensor - torch.tensor([0.485, 0.456, 0.406])[:, None, None]) / torch.tensor(
            [0.229, 0.224, 0.225]
        )[:, None, None]
        values = self.forward(tensor[None])[0].cpu().numpy()
        if values.shape != (2,) or not np.isfinite(values).all():
            raise ValueError("Invalid normalized model output")
        return values


def calibration(subject, size):
    params = loadmat(LOCAL / (subject + "-Camera.mat"))
    return Calibration(params["cameraMatrix"], params["distCoeffs"], size)


def measured(records, key):
    valid = [r for r in records if r[key] is not None]
    result = directional_metrics(
        [r["truth_direction"] for r in records], [direction(r[key]) for r in records], CLASSES
    )
    result["angle_MAE_available"] = (
        np.mean([np.abs(np.array(r[key]) - r["truth_angles"]) for r in valid], axis=0).tolist()
        if valid
        else None
    )
    result["unavailable_counted_UNKNOWN"] = len(records) - len(valid)
    result["missing_truth_classes"] = [k for k in CLASSES if result["per_class"][k]["support"] == 0]
    return result


def main():
    if (OUT / "gaze-development.json").exists():
        raise ValueError("Do not repeat development inference unchanged")
    rows = [
        r
        for r in read(ROOT / "reports/independent-v2/mpiiface-selection.json")["records"]
        if r["split"] == "development"
    ]
    files = {r["id"]: r for r in read(ROOT / "reports/independent-v2/mpiiface-files.json")}
    baseline = read(ROOT / "reports/independent-v2/gaze-landmarks-development.json")
    baseline_records = {r["id"]: r for r in baseline["records"]}
    save(
        "gaze-development-protocol.json",
        {
            "subjects": ["p02", "p03"],
            "images": len(rows),
            "inference_inputs": (
                "RGB image, estimated FAN68 landmarks and original camera "
                "intrinsics/distortion only"
            ),
            "forbidden_inference_inputs": [
                "gaze targets",
                "GT face center",
                "publisher estimated head pose",
                "human-reviewed landmarks",
            ],
            "normalization": (
                "ETH eye/nose center from generic metric3D template PnP;960 "
                "focal/.6m/224RGB; modified rotation-only denormalization"
            ),
            "pose_variants": ["all68", "six"],
            "threshold_degrees": 10,
            "axis_signs": "Fixed analytic camera yaw-right/pitch-down, not fitted",
            "head_compensation_control": (
                "Same predicted normalized gaze without inverse rotation, diagnostic only"
            ),
            "selection": (
                "Highest development supported macro-F1; tie lower angularMAE; no final consulted"
            ),
            "missing_or_unreliable_geometry": (
                "UNKNOWN counts in denominator; UNKNOWN accuracy requires labeled "
                "negatives not supplied by this cohort"
            ),
            "native_model": (
                "TorchvisionResNet18 strict-loads author's timmResNet18 state; "
                "require numeric timm parity before acceptance"
            ),
            "application_enabled": False,
        },
    )
    if torch.cuda.mem_get_info()[0] < 1024**3:
        raise RuntimeError("GPU busy; preserve other jobs")
    torch.cuda.set_per_process_memory_fraction(0.45)
    torch.set_num_threads(2)
    cv2.setNumThreads(2)
    torch.cuda.reset_peak_memory_stats()
    monitor = Monitor()
    detector = SCRFDDetector(V2 / "scrfd-10g.onnx", input_size=640, threshold=0.3)
    fan = FANLandmarks(V2 / "2dfan.pth")
    model = NormalizedModel()
    records = {"all68": [], "six": []}
    latency = {"shared_detector_landmarks": [], "all68": [], "six": []}
    try:
        for row in rows:
            file = files[row["id"]]
            path = V2 / file["path"]
            assert sha(path) == file["sha256"]
            rgb = cv2.cvtColor(cv2.imread(str(path)), cv2.COLOR_BGR2RGB)
            tick = time.perf_counter()
            faces = detector.detect(rgb)
            points = fan.detect(rgb, faces[0]["bbox"]) if len(faces) == 1 else None
            shared_ms = (time.perf_counter() - tick) * 1000
            latency["shared_detector_landmarks"].append(shared_ms)
            camera = calibration(row["subject"], rgb.shape[1::-1])
            # Evaluation-only labels enter here; never passed to model or normalizer.
            vector = np.subtract(row["target_camera_xyz"], row["face_center_camera_xyz"])
            truth = np.degrees(
                [
                    np.arctan2(vector[0], -vector[2]),
                    np.arctan2(vector[1], np.hypot(vector[0], vector[2])),
                ]
            )
            for fit in records:
                tick = time.perf_counter()
                angles = control = info = None
                error = None
                try:
                    patch, rot, info = MetricNormalizer(camera, fit=fit).prepare(rgb, points)
                    raw = model.predict(patch)
                    angles = camera_angles(raw, rot).tolist()
                    control = camera_angles(raw, np.eye(3)).tolist()
                except (ValueError, RuntimeError, cv2.error) as exception:
                    error = type(exception).__name__ + ": " + str(exception)
                latency[fit].append((time.perf_counter() - tick) * 1000)
                records[fit].append(
                    {
                        "id": row["id"],
                        "subject": row["subject"],
                        "truth_angles": truth.tolist(),
                        "truth_direction": direction(truth),
                        "camera_angles": angles,
                        "without_rotation": control,
                        "geometry": info,
                        "failure": error,
                        "baseline_camera_angles": baseline_records[row["id"]]["camera_angles"],
                    }
                )
        results = {}
        for fit, values in records.items():
            results[fit] = {
                "metrics": measured(values, "camera_angles"),
                "without_rotation_control": measured(values, "without_rotation"),
                "per_subject": {
                    s: measured([r for r in values if r["subject"] == s], "camera_angles")
                    for s in ["p02", "p03"]
                },
                "normalization_model_latency": stats(latency[fit]),
                "combined_latency_including_shared_detector_FAN": stats(
                    [
                        a + b
                        for a, b in zip(
                            latency[fit], latency["shared_detector_landmarks"], strict=True
                        )
                    ]
                ),
                "records": values,
            }
        choice = max(
            results,
            key=lambda k: (
                results[k]["metrics"]["macro_f1_supported_classes"],
                -sum(results[k]["metrics"]["angle_MAE_available"] or [999]),
            ),
        )
        save(
            "gaze-development.json",
            {
                "results": results,
                "selected_geometry": choice,
                "baseline_metrics": baseline["gaze_metrics"],
                "resources": monitor.close(),
                "peak_torch_allocated_bytes": torch.cuda.max_memory_allocated(),
                "devices": {"detector": detector.device, "FAN": fan.device, "gaze": model.device},
                "application_enabled": False,
            },
        )
        save(
            "gaze-development-choice.json",
            {
                "fit": choice,
                "macro_F1": results[choice]["metrics"]["macro_f1_supported_classes"],
                "baseline_F1": baseline["gaze_metrics"]["macro_f1_supported_classes"],
                "fixed_threshold_degrees": 10,
                "final_opened": False,
            },
        )
        print(
            {
                "choice": choice,
                "scores": {
                    k: v["metrics"]["macro_f1_supported_classes"] for k, v in results.items()
                },
                "baseline": baseline["gaze_metrics"]["macro_f1_supported_classes"],
            },
            flush=True,
        )
    finally:
        detector.close()
        fan.close()
        model.close()
        if monitor.thread.is_alive():
            monitor.close()


if __name__ == "__main__":
    main()
