"""Check task/label/calibration suitability before any further gaze or PAD search."""

from collections import Counter

import numpy as np
from optimization3 import ROOT, checkpoint, read, save, sha
from scipy.io import loadmat


def main():
    plan = read(ROOT / "reports/independent-v2/mpiiface-selection.json")
    records = read(ROOT / "reports/independent-v2/gaze-landmarks-development.json")["records"]
    labels = Counter(r["gaze_reference"] for r in records)
    rows = [r for r in plan["records"] if r["split"] == "development"]
    eyes = []
    for row in rows:
        points = np.array(row["human_reviewed_six_landmarks_xy"]).reshape(6, 2)
        eyes.extend([np.linalg.norm(points[0] - points[1]), np.linalg.norm(points[2] - points[3])])
    calibration = {}
    for subject in ["p02", "p03"]:
        path = ROOT / ".local/optimization-pass-02" / (subject + "-Camera.mat")
        data = loadmat(path)
        calibration[subject] = {
            "sha256": sha(path),
            "checkerboard_calibration_RMS_pixels": float(data["retval"].item()),
            "focal_px": [float(data["cameraMatrix"][i, i]) for i in [0, 1]],
            "distortion_coefficients_present": True,
        }
    audit = {
        "data": "Existing60 development images p02/p03; no new final inference",
        "definition": (
            "Publisher nominal screen fixation transformed to "
            "target-minus-face-center camera vector; yaw=atan2(x,-z), "
            "pitch=atan2(y,hypot(x,z)), degrees; fixed10deg horizontal-priority "
            "labels"
        ),
        "ground_truth_is_not": [
            "Eye-in-head rotation alone",
            "Anatomical pupil/iris center",
            "Screen coordinates inferred by the model",
            "Looking-away/cheating ground truth",
        ],
        "screen_camera_mismatch": (
            "Screen-center fixation need not be optical CENTER: a screen below the "
            "camera may correctly yield camera DOWN. Do not reinterpret this as exam "
            "misconduct."
        ),
        "parsing_audit": (
            "Publisher path+27 fields; first26 numeric fields contain gaze_screen2, "
            "landmarks12, head_rotation3, head_translation3, face_center3,target3. "
            "Only target-face vector forms gaze labels; no annotated head pose enters "
            "inference."
        ),
        "units_audit": (
            "Both target and face center are in matching camera millimeters; "
            "subtraction then normalized angular conversion is unit invariant. Metric "
            "normalizer uses estimated template meters and matching0.6m virtual "
            "distance."
        ),
        "class_counts_development": dict(labels),
        "missing_truth_classes": [
            c for c in ["LEFT", "RIGHT", "UP", "DOWN", "CENTER", "UNKNOWN"] if labels[c] == 0
        ],
        "eye_corner_width_px_quantiles": np.quantile(eyes, [0, 0.1, 0.5, 0.9, 1]).tolist(),
        "calibration": calibration,
        "implementation_validation": (
            "Pass02 seven geometry tests and exact CPU/CUDA timm parity; no evidence "
            "a simple axis swap fixes poor cross-person generalization"
        ),
        "UNKNOWN": (
            "Bad geometry/flat or invalid crops abstain functionally; no "
            "independently labeled UNKNOWN cohort. UNKNOWN prediction coverage is not "
            "UNKNOWN accuracy."
        ),
        "head_compensation": (
            "Metric image-estimated PnP normalization and inverse rotation tested in "
            "pass02; constant offset improves one person but harms another. Do not "
            "retry unchanged."
        ),
        "iris_decision": (
            "No new iris weights: pupil ground truth and participant/session screen "
            "calibration absent; eye image widths alone do not establish useful iris "
            "accuracy or exact screen gaze."
        ),
        "retained_estimator": (
            "Existing L2CS57.29% held-out supported macroF1 remains an unqualified "
            "diagnostic; source authentication and missing-class coverage still block "
            "promotion"
        ),
        "next_requirement": (
            "Representative independently labeled directions with explicit "
            "camera-versus-eye/screen task, calibrated cameras and UP/UNKNOWN cases; "
            "no further model download justified now"
        ),
        "application_enabled": False,
    }
    save("gaze-strategy-audit.json", audit)
    artifact = next(
        r
        for r in read(ROOT / "model_cards/artifacts.json")["artifacts"]
        if r["id"] == "MiniFASNetV2-2.7-80x80"
    )
    assert sha(ROOT / artifact["path"]) == artifact["sha256"]
    save(
        "pad-scope-availability.json",
        {
            "scope": (
                "Latest and retained owned instructions make PAD conditional: if "
                "approved/required, if applicable. No unconditional approved FYP "
                "requirement or numeric acceptance limits found in retained owned "
                "prompts."
            ),
            "mandatory_status": "NOT_ESTABLISHED_BY_AVAILABLE_APPROVED_SCOPE",
            "artifact_available": True,
            "artifact_path": artifact["path"],
            "sha256": artifact["sha256"],
            "model_executed": "Existing CPU/CUDA functional checks and NUAA GPU diagnostic",
            "evaluation_data_available": (
                "NUAA original publisher-linked licensed noncommercial research "
                "photograph subset is cached"
            ),
            "download_blocker": False,
            "model_runtime_blocker": False,
            "metrics_evidence": "optimization-pass-01/pad-final.json",
            "actual_blockers": [
                "No approved APCER/BPCER/ACER numerical gates",
                "Small correlated9-ID photograph-only holdout",
                "39/136 inputs unavailable because single-face condition fails",
                "Private MiniFAS pretraining overlap unresolved",
            ],
            "unsupported_attacks": [
                "Screen/video replay",
                "3D masks",
                "Other presentation instruments and unseen devices",
            ],
            "decision": (
                "No further repetitive access/model search; keep PAD disabled and do "
                "not invent acceptance criteria"
            ),
            "application_enabled": False,
        },
    )
    checkpoint(
        {
            "id": "G_P_SCOPE_AUDIT",
            "status": "COMPLETE_NO_NEW_MODELS",
            "evidence": [
                "optimization-pass-03/gaze-strategy-audit.json",
                "optimization-pass-03/pad-scope-availability.json",
            ],
        },
        (
            "Finish BIWI acquisition/head qualification and verification availability "
            "diagnosis; preserve gaze/PAD disabled with precise task/criteria "
            "blockers."
        ),
    )
    print(
        {
            "gaze_class_counts": dict(labels),
            "median_eye_width_px": float(np.median(eyes)),
            "PAD_weights_available": True,
            "PAD_numeric_gates": None,
        },
        flush=True,
    )


if __name__ == "__main__":
    main()
