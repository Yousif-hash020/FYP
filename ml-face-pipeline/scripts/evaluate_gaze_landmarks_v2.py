"""Fresh-subject camera-gaze and six human-reviewed landmark evaluation."""

import argparse
import itertools
import time

import cv2
import numpy as np
import torch
from evaluate import Monitor, stats
from study_v2 import LOCAL, REPORT, ROOT, load, save, sha

from neuroproctor_face.detection import DlibLandmarks
from neuroproctor_face.evaluation import directional_metrics
from neuroproctor_face.geometry import eye_direction
from neuroproctor_face.landmarks import FANLandmarks
from neuroproctor_face.learned import LearnedGaze
from neuroproctor_face.scrfd import SCRFDDetector


def direction(angles):
    if angles is None:
        return "UNKNOWN"
    yaw, pitch = angles
    return (
        "RIGHT"
        if yaw >= 10
        else "LEFT"
        if yaw <= -10
        else "DOWN"
        if pitch >= 10
        else "UP"
        if pitch <= -10
        else "CENTER"
    )


def main(split):
    if (REPORT / f"gaze-landmarks-{split}.json").exists():
        raise ValueError("Preserve fresh evidence")
    if split == "development":
        save(
            "gaze-landmarks-protocol.json",
            {
                "data": (
                    "fresh MPIIFaceGaze subjects p02,p03 development; p04,p05,p06 "
                    "final, 30 frames/person frozen"
                ),
                "gaze": (
                    "camera-relative target-minus-face-center vector, positive x "
                    "RIGHT, positive y DOWN; fixed10deg yaw then pitch"
                ),
                "gaze_model": "Gaze360-trained L2CS mirror; never MPII-trained weights",
                "selection": (
                    "minimum development camera-angle MAE among axis order/sign "
                    "conventions; no final tuning"
                ),
                "landmark_model": (
                    "native 2D-FAN4; publisher195scale/-.12height crop, single "
                    "forward no flipTTA, subpixel coordinates"
                ),
                "six_landmark_mapping": [36, 39, 42, 45, 48, 54],
                "landmark_normalizer": "distance between GT eye-corner midpoints",
                "six_point_screen": {"NME_max": 0.08, "failure_over_point1_max": 0.1},
                "limits": (
                    "six manual points are not a full68 qualification; no "
                    "anatomical pupil/blink/iris labels; UP/UNKNOWN class coverage "
                    "may be insufficient"
                ),
                "original_coordinates": (
                    "publisher text xy retained; original indexing ambiguity "
                    "<=1pixel remains explicit"
                ),
                "application_enabled": False,
            },
        )
    if torch.cuda.mem_get_info()[0] < 1024**3:
        raise RuntimeError("GPU busy")
    torch.set_num_threads(2)
    cv2.setNumThreads(2)
    torch.cuda.set_per_process_memory_fraction(0.4)
    rows = [r for r in load("mpiiface-selection.json")["records"] if r["split"] == split]
    files = {r["id"]: r for r in load("mpiiface-files.json")}
    detector = SCRFDDetector(LOCAL / "scrfd-10g.onnx", input_size=640, threshold=0.3)
    fan = FANLandmarks(LOCAL / "2dfan.pth")
    dlib = DlibLandmarks(
        ROOT.parent
        / (
            ".local_ai_staging/sania_surveillance/original_models/shape_pre"
            "dictor_68_face_landmarks.dat"
        )
    )
    gaze = LearnedGaze(LOCAL / "l2cs-gaze360.pth")
    monitor = Monitor()
    records = []
    times = []
    try:
        for row in rows:
            file = files[row["id"]]
            path = LOCAL / file["path"]
            if sha(path) != file["sha256"]:
                raise ValueError("Fresh image changed")
            rgb = cv2.cvtColor(cv2.imread(str(path)), cv2.COLOR_BGR2RGB)
            vector = np.subtract(row["target_camera_xyz"], row["face_center_camera_xyz"])
            truth = np.degrees(
                [
                    np.arctan2(vector[0], -vector[2]),
                    np.arctan2(vector[1], np.hypot(vector[0], vector[2])),
                ]
            )
            target = np.array(row["human_reviewed_six_landmarks_xy"]).reshape(6, 2)
            normalizer = np.linalg.norm(target[:2].mean(axis=0) - target[2:4].mean(axis=0))
            tick = time.perf_counter()
            faces = detector.detect(rgb)
            points = None
            old = None
            observed = None
            if len(faces) == 1:
                points = fan.detect(rgb, faces[0]["bbox"])
                old = dlib.detect(rgb, faces[0]["bbox"])
                observed = gaze.estimate(rgb, faces[0]["bbox"])
            times.append((time.perf_counter() - tick) * 1000)
            nmes = {}
            for name, p in [("FAN", points), ("dlib", old)]:
                nmes[name] = (
                    None
                    if p is None
                    else float(
                        np.linalg.norm(p[[36, 39, 42, 45, 48, 54]] - target, axis=1).mean()
                        / normalizer
                    )
                )
            heuristic = (
                "UNKNOWN"
                if old is None
                else eye_direction(cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY), old)[0]
            )
            records.append(
                {
                    "id": row["id"],
                    "subject": row["subject"],
                    "reference_angles": truth.tolist(),
                    "raw_model_angles": None if observed is None else observed.tolist(),
                    "gaze_reference": direction(truth),
                    "legacy_eye_heuristic": heuristic,
                    "six_point_nme": nmes,
                }
            )
        if split == "development":
            choices = []
            for order, signs in itertools.product(
                [(0, 1), (1, 0)], itertools.product([-1, 1], repeat=2)
            ):
                errors = [
                    np.abs(
                        np.array(r["raw_model_angles"])[list(order)] * signs - r["reference_angles"]
                    ).mean()
                    for r in records
                    if r["raw_model_angles"] is not None
                ]
                choices.append(
                    {
                        "order": list(order),
                        "signs": list(signs),
                        "development_angle_MAE": float(np.mean(errors)),
                    }
                )
            choice = min(choices, key=lambda c: c["development_angle_MAE"])
            save(
                "gaze-choice.json",
                {**choice, "frozen_before_final": True, "direction_threshold_degrees": 10},
            )
        else:
            choice = load("gaze-choice.json")
        for row in records:
            raw = row["raw_model_angles"]
            angles = None if raw is None else np.array(raw)[choice["order"]] * choice["signs"]
            row["gaze_predicted"] = direction(angles)
            row["camera_angles"] = None if angles is None else angles.tolist()
        classes = ["LEFT", "RIGHT", "UP", "DOWN", "CENTER", "UNKNOWN"]
        metrics = directional_metrics(
            [r["gaze_reference"] for r in records], [r["gaze_predicted"] for r in records], classes
        )
        landmarks = {}
        for name in ["FAN", "dlib"]:
            values = [r["six_point_nme"][name] for r in records]
            landmarks[name] = {
                "samples": len(values),
                "available": sum(v is not None for v in values),
                "NME_available": float(np.mean([v for v in values if v is not None])),
                "failure_rate_including_unavailable": sum(v is None or v > 0.1 for v in values)
                / len(values),
            }
        save(
            f"gaze-landmarks-{split}.json",
            {
                "split": split,
                "gaze_metrics": metrics,
                "six_point_landmarks": landmarks,
                "legacy_heuristic_metrics": directional_metrics(
                    [r["gaze_reference"] for r in records],
                    [r["legacy_eye_heuristic"] for r in records],
                    classes,
                ),
                "latency_including_both_landmark_predictors": stats(times),
                "records": records,
                "model_devices": {
                    "face": detector.device,
                    "landmarks": fan.device,
                    "gaze": gaze.device,
                },
                "resources": monitor.close(),
                "application_enabled": False,
            },
        )
        print(
            {
                "split": split,
                "gaze_macro_F1": metrics["macro_f1_supported_classes"],
                "landmarks": landmarks,
                "convention": choice,
            },
            flush=True,
        )
    finally:
        detector.close()
        fan.close()
        gaze.close()


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--split", choices=["development", "final"], required=True)
    main(p.parse_args().split)
