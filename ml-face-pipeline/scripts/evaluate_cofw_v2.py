"""Published-preset FAN comparison on already-opened COFW, not fresh qualification."""

import time

import cv2
import numpy as np
import torch
from evaluate import stats
from scipy.io import loadmat
from study_v2 import DATA1, LOCAL, REPORT, ROOT, assert_v1, save

from neuroproctor_face.accuracy import landmark_metrics
from neuroproctor_face.detection import DlibLandmarks
from neuroproctor_face.landmarks import FANLandmarks
from neuroproctor_face.scrfd import SCRFDDetector


def main():
    import h5py

    assert_v1()
    if (REPORT / "cofw-comparison.json").exists():
        raise ValueError("Preserve comparison")
    save(
        "cofw-comparison-protocol.json",
        {
            "status": "ALREADY_OPENED_BENCHMARK_DIAGNOSTIC",
            "test_tuning": False,
            "candidate": "one published 2DFAN4 preset, no crop/heatmap parameter grid",
            "normalization": "GT eye centers36:42 vs42:48",
            "failure": "NME>.1 or unavailable",
            "criterion": (
                "NME<=.08, failure<=.1; meeting on opened data cannot qualify fresh full68 accuracy"
            ),
            "source": "same507 COFW native68 human test labels as v1",
        },
    )
    torch.set_num_threads(2)
    cv2.setNumThreads(2)
    torch.cuda.set_per_process_memory_fraction(0.4)
    with h5py.File(DATA1 / "COFW_test.mat", "r") as archive:
        images = [np.asarray(archive[r]).T for r in np.asarray(archive["IsT"]).reshape(-1)]
    targets = []
    occ = []
    for i in range(1, 508):
        ann = loadmat(DATA1 / "cofw68" / f"{i}_points.mat")
        p = np.asarray(ann["Points"], float)
        targets.append((p if p.shape == (68, 2) else p.T) - 1)
        occ.append(np.asarray(ann["Occ"]).reshape(-1).astype(bool))
    detector = SCRFDDetector(LOCAL / "scrfd-10g.onnx", input_size=640, threshold=0.3)
    fan = FANLandmarks(LOCAL / "2dfan.pth")
    old = DlibLandmarks(
        ROOT.parent
        / (
            ".local_ai_staging/sania_surveillance/original_models/shape_pre"
            "dictor_68_face_landmarks.dat"
        )
    )
    observed = {"FAN": [], "dlib_same_scrfd_boxes": []}
    times = []
    for image in images:
        rgb = cv2.cvtColor(image, cv2.COLOR_GRAY2RGB)
        tick = time.perf_counter()
        faces = detector.detect(rgb)
        for name, model in [("FAN", fan), ("dlib_same_scrfd_boxes", old)]:
            observed[name].append(model.detect(rgb, faces[0]["bbox"]) if len(faces) == 1 else None)
        times.append((time.perf_counter() - tick) * 1000)
    metrics = {}
    for name, values in observed.items():
        metric = landmark_metrics(targets, values, normalization="eye_centers")
        errors = []
        for gt, pred, mask in zip(targets, values, occ, strict=True):
            if pred is None:
                continue
            norm = np.linalg.norm(gt[36:42].mean(axis=0) - gt[42:48].mean(axis=0))
            errors.extend((np.linalg.norm(gt - pred, axis=1) / norm)[mask].tolist())
        metric["occluded_point_NME_available"] = float(np.mean(errors)) if errors else None
        metrics[name] = metric
    detector.close()
    fan.close()
    save(
        "cofw-comparison.json",
        {
            "metrics": metrics,
            "latency_both_predictors": stats(times),
            "fresh_qualification": False,
            "preset_tuning_on_cofw": False,
            "production_accepted": False,
        },
    )
    print(
        {
            name: {
                k: v
                for k, v in m.items()
                if k in {"NME_available_only", "failure_rate_including_unavailable", "available"}
            }
            for name, m in metrics.items()
        },
        flush=True,
    )


if __name__ == "__main__":
    main()
