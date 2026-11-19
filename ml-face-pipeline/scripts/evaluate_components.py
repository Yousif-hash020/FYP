"""Independent native landmark, nominal head-pose and gaze-label evaluations."""

import argparse
import hashlib
import json
import time
from uuid import uuid4

import cv2
import numpy as np
import torch
from bootstrap import ROOT
from evaluate import Monitor, stats
from scipy.io import loadmat

from neuroproctor_face import FacePipeline, SessionRef
from neuroproctor_face.accuracy import landmark_metrics
from neuroproctor_face.detection import DlibLandmarks, YuNetDetector
from neuroproctor_face.evaluation import directional_metrics
from neuroproctor_face.geometry import PoseConfig, PoseState

LOCAL, REPORT = ROOT / ".local/independent-v1", ROOT / "reports/independent-v1"


def save(name, data):
    (REPORT / name).write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")


class RecordedLandmarks:
    """Evaluation instrumentation; one real predictor call, cleared per frame."""

    def __init__(self):
        self.backend = DlibLandmarks(
            ROOT.parent
            / (
                ".local_ai_staging/sania_surveillance/original_models/shape_p"
                "redictor_68_face_landmarks.dat"
            )
        )
        self.model_id = self.backend.model_id
        self.points = None

    def detect(self, rgb, box):
        self.points = self.backend.detect(rgb, box)
        return self.points


def pipeline(size, threshold):
    key = SessionRef(uuid4(), uuid4(), uuid4())
    points = RecordedLandmarks()
    runtime = FacePipeline(
        YuNetDetector(
            ROOT / ".local/yunet.onnx", input_size=size, threshold=threshold, compiled=True
        ),
        points,
        authorize=lambda scope: scope == key,
    )
    return runtime, key, points


def frame_result(runtime, key, points, rgb):
    runtime.close_session(key)
    points.points = None
    return runtime.process_frame(rgb, key, 0)


def cofw():
    protocol = json.loads((REPORT / "cofw-protocol.json").read_text())
    choice = json.loads((REPORT / "face-choice.json").read_text())
    try:
        images = loadmat(LOCAL / "COFW_test.mat")["IsT"].reshape(-1)
    except NotImplementedError:
        import h5py

        with h5py.File(LOCAL / "COFW_test.mat", "r") as archive:
            # MATLAB/HDF5 stores image dimensions in reverse order.
            references = np.asarray(archive["IsT"]).reshape(-1)
            images = [np.asarray(archive[reference]).T for reference in references]
        if len(images) != 507 or any(image.ndim != 2 for image in images):
            raise ValueError("Unexpected COFW grayscale image layout") from None
    initial = loadmat(LOCAL / "cofw68_test_bboxes.mat")
    print("cofw_initialization_keys", [k for k in initial if not k.startswith("__")], flush=True)
    # Author source stores the standardized detection initializations as bboxes.
    boxes = next(
        v
        for k, v in initial.items()
        if not k.startswith("__") and np.asarray(v).shape in {(507, 4), (4, 507)}
    )
    boxes = boxes if boxes.shape == (507, 4) else boxes.T
    reference, visibility = [], []
    for index in range(1, 508):
        annotation = loadmat(LOCAL / "cofw68" / f"{index}_points.mat")
        xy = np.asarray(annotation["Points"], float)
        xy = xy if xy.shape == (68, 2) else xy.T
        if xy.shape != (68, 2):
            raise ValueError("Unexpected native manual landmark shape")
        reference.append(xy - 1.0)  # MATLAB 1-based annotation coordinates.
        visibility.append(np.asarray(annotation["Occ"]).reshape(-1).astype(bool))
    report = {
        "protocol": protocol,
        "measurement_protocol": json.loads((REPORT / "cofw-metric-protocol.json").read_text()),
        "models": {},
        "holdout_tuning": False,
        "production_accepted": False,
    }
    for label, size, threshold in [
        ("baseline_320", 320, 0.7),
        ("frozen_face_candidate", choice["input_size"], choice["threshold"]),
    ]:
        runtime, key, points = pipeline(size, threshold)
        predicted, standalone, times, states = [], [], [], []
        for index, image in enumerate(images):
            rgb = cv2.cvtColor(image, cv2.COLOR_GRAY2RGB) if image.ndim == 2 else image
            tick = time.perf_counter()
            result = frame_result(runtime, key, points, rgb)
            times.append((time.perf_counter() - tick) * 1000)
            predicted.append(None if points.points is None else points.points.copy())
            states.append(result["face"]["quality"])
            if label == "baseline_320":
                x, y, w, h = boxes[index]
                box = [
                    max(0.0, x - 1),
                    max(0.0, y - 1),
                    min(rgb.shape[1], x - 1 + w),
                    min(rgb.shape[0], y - 1 + h),
                ]
                standalone.append(points.backend.detect(rgb, box))
        metric = landmark_metrics(reference, predicted, normalization="eye_centers")
        metric["secondary_outer_corner_metrics"] = landmark_metrics(reference, predicted)
        metric["latency"] = stats(times)
        metric["quality_states"] = {name: states.count(name) for name in set(states)}
        metric["occlusion_strata"] = {}
        for name, condition in (("some_landmarks_occluded", True), ("none_occluded", False)):
            selected = [i for i, values in enumerate(visibility) if bool(values.any()) == condition]
            metric["occlusion_strata"][name] = (
                landmark_metrics(
                    [reference[i] for i in selected],
                    [predicted[i] for i in selected],
                    normalization="eye_centers",
                )
                if selected
                else None
            )
        report["models"][label] = metric
        if standalone:
            report["provided_box_predictor_only"] = landmark_metrics(
                reference, standalone, normalization="eye_centers"
            )
        runtime.close()
        print(
            json.dumps(
                {
                    "cofw": label,
                    "NME": metric["NME_available_only"],
                    "fail_rate": metric["failure_rate_including_unavailable"],
                }
            ),
            flush=True,
        )
    save("cofw-holdout.json", report)


def head(split):
    manifest = REPORT / "pointing04-selection.json"
    plan = json.loads(manifest.read_text())
    rows = [row for row in plan["records"] if row["split"] == split]
    choice = json.loads((REPORT / "face-choice.json").read_text())
    runtime, key, points = pipeline(choice["input_size"], choice["threshold"])
    results, elapsed = [], []
    for row in rows:
        path = LOCAL / row["relative_path"]
        if hashlib.sha256(path.read_bytes()).hexdigest() != row["sha256"]:
            raise ValueError("Head-pose image hash changed")
        rgb = cv2.cvtColor(cv2.imread(str(path)), cv2.COLOR_BGR2RGB)
        tick = time.perf_counter()
        result = frame_result(runtime, key, points, rgb)
        elapsed.append((time.perf_counter() - tick) * 1000)
        results.append(
            {
                **row,
                "angles": result["head_pose"]["angles"],
                "eye_direction": result["eye_direction"]["direction"],
                "quality": result["face"]["quality"],
            }
        )
    runtime.close()
    baselines = {
        row["subject"]: row["angles"]
        for row in results
        if row["tilt_up_degrees"] == row["pan_right_degrees"] == 0
    }
    state = PoseState(PoseConfig(smoothing_frames=1))
    truth, observed, angle_errors = [], [], []
    for row in results:
        tilt, pan = row["tilt_up_degrees"], row["pan_right_degrees"]
        label = (
            "RIGHT"
            if pan >= 20
            else "LEFT"
            if pan <= -20
            else "UP"
            if tilt >= 15
            else "DOWN"
            if tilt <= -15
            else "FORWARD"
        )
        base = baselines.get(row["subject"])
        offsets = (
            None if base is None or row["angles"] is None else np.subtract(row["angles"], base)
        )
        predicted = state.direction(offsets)
        truth.append(label)
        observed.append(predicted)
        row.update(
            reference_direction=label,
            direction=predicted,
            relative_angles=None if offsets is None else offsets.tolist(),
        )
        if offsets is not None:
            angle_errors.append([abs(float(offsets[0]) + tilt), abs(float(offsets[1]) - pan)])
    classes = ["FORWARD", "LEFT", "RIGHT", "UP", "DOWN", "TILTED", "UNKNOWN"]
    report = {
        "split": split,
        "images": len(rows),
        "subjects": sorted(baselines),
        "frozen_manifest_sha256": hashlib.sha256(manifest.read_bytes()).hexdigest(),
        "static_same_subject_neutral_calibration": True,
        "not_natural_sequence_calibration": True,
        "direction_metrics": directional_metrics(truth, observed, classes),
        "pitch_yaw_MAE_available_nominal_targets_only": np.mean(angle_errors, axis=0).tolist()
        if angle_errors
        else None,
        "angle_error_samples": len(angle_errors),
        "roll_error": None,
        "latency": stats(elapsed),
        "records": results,
        "production_accepted": False,
    }
    threshold_choice = REPORT / "head-threshold-choice.json"
    if threshold_choice.exists():
        configuration = json.loads(threshold_choice.read_text())["configuration"]
        calibrated_state = PoseState(PoseConfig(**configuration))
        calibrated = [calibrated_state.direction(row["relative_angles"]) for row in results]
        report["development_selected_thresholds"] = configuration
        report["threshold_calibrated_metrics"] = directional_metrics(truth, calibrated, classes)
    save(f"head-{split}.json", report)
    print(
        json.dumps({"head": split, "images": len(rows), "metrics": report["direction_metrics"]}),
        flush=True,
    )


def eyes(split):
    manifest = REPORT / "mpiiface-selection.json"
    plan = json.loads(manifest.read_text())
    files = {row["id"]: row for row in json.loads((REPORT / "mpiiface-files.json").read_text())}
    rows = [row for row in plan["records"] if row["split"] == split]
    choice = json.loads((REPORT / "face-choice.json").read_text())
    runtime, key, points = pipeline(choice["input_size"], choice["threshold"])
    truth, observed, results, elapsed = [], [], [], []
    for row in rows:
        file = files[row["id"]]
        path = LOCAL / file["path"]
        if hashlib.sha256(path.read_bytes()).hexdigest() != file["sha256"]:
            raise ValueError("Gaze image hash changed")
        rgb = cv2.cvtColor(cv2.imread(str(path)), cv2.COLOR_BGR2RGB)
        vector = np.subtract(row["target_camera_xyz"], row["face_center_camera_xyz"])
        yaw = float(np.degrees(np.arctan2(vector[0], -vector[2])))
        pitch = float(np.degrees(np.arctan2(vector[1], np.hypot(vector[0], vector[2]))))
        label = (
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
        tick = time.perf_counter()
        result = frame_result(runtime, key, points, rgb)
        elapsed.append((time.perf_counter() - tick) * 1000)
        predicted = result["eye_direction"]["direction"]
        truth.append(label)
        observed.append(predicted)
        results.append(
            {
                "id": row["id"],
                "subject": row["subject"],
                "reference": label,
                "predicted": predicted,
                "quality": result["face"]["quality"],
                "camera_gaze_yaw_pitch": [yaw, pitch],
            }
        )
    runtime.close()
    report = {
        "split": split,
        "images": len(rows),
        "subjects": sorted({row["subject"] for row in rows}),
        "frozen_manifest_sha256": hashlib.sha256(manifest.read_bytes()).hexdigest(),
        "metrics": directional_metrics(
            truth, observed, ["LEFT", "RIGHT", "UP", "DOWN", "CENTER", "UNKNOWN"]
        ),
        "latency": stats(elapsed),
        "ground_truth": (
            "Publisher controlled fixation/calibration target vector; not head-pose model labels"
        ),
        "blink_or_glasses_accuracy": None,
        "records": results,
        "production_accepted": False,
    }
    save(f"eyes-{split}.json", report)
    print(
        json.dumps({"eyes": split, "images": len(rows), "metrics": report["metrics"]}), flush=True
    )


def main(task, split):
    output = REPORT / ("cofw-holdout.json" if task == "cofw" else f"{task}-{split}.json")
    if output.exists():
        raise ValueError("Do not overwrite independent results")
    if not torch.cuda.is_available() or torch.cuda.mem_get_info()[0] < 512 * 1024**2:
        raise RuntimeError("GPU busy or unavailable")
    torch.set_num_threads(2)
    cv2.setNumThreads(2)
    torch.cuda.set_per_process_memory_fraction(0.25)
    monitor = Monitor()
    try:
        {"cofw": lambda: cofw(), "head": lambda: head(split), "eyes": lambda: eyes(split)}[task]()
    finally:
        save(task + "-" + split + "-resources.json", monitor.close())


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--task", choices=["cofw", "head", "eyes"], required=True)
    parser.add_argument("--split", choices=["development", "holdout"], default="development")
    args = parser.parse_args()
    main(args.task, args.split)
