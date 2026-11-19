"""Reconcile existing qualification evidence without opening sealed test images.

This audits artifacts and metrics; it does not rerun inference or certify rights.
"""

import hashlib
import json
import math
from datetime import UTC, datetime
from pathlib import Path


def digest(path):
    value = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            value.update(block)
    return value.hexdigest()


def main():
    root = Path.cwd()
    config = json.loads((root / "ml/configs/monitoring-experimental-v1.json").read_text())
    phone = json.loads(
        (root / "ml/reports/sania-phone-development-evaluation-20261028.json").read_text()
    )
    person = json.loads((root / "ml/reports/person-gpu-functional-20261028.json").read_text())
    triage = json.loads(
        (root / "ml/reports/person-image-review-completion-20261028.json").read_text()
    )
    geometry = json.loads(
        (root / "ml/reports/sprint25-directional-geometry-20261028.json").read_text()
    )
    artifacts = {}
    for name, path, expected in (
        (
            "phone",
            root / ".local_ai_staging/sania_surveillance/original_models/best_yolov12.pt",
            config["phone"]["artifact_sha256"],
        ),
        (
            "person",
            Path("D:/NeuroProctorML/pretrained/ssdlite320_mobilenet_v3_large_coco-a79551df.pth"),
            config["person"]["artifact_sha256"],
        ),
        (
            "landmarks",
            root
            / ".local_ai_staging/sania_surveillance/original_models"
            / "shape_predictor_68_face_landmarks.dat",
            "fbdc2cb80eb9aa7a758672cbfdda32ba6300efe9b6e6c7a299ff7e736b11b92f",
        ),
    ):
        actual = digest(path)
        assert actual == expected, "Existing artifact no longer matches qualification evidence"
        artifacts[name] = {"sha256": actual, "bytes": path.stat().st_size, "verified": True}
    assert phone["model"]["sha256"] == artifacts["phone"]["sha256"]
    assert person["model"]["sha256"] == artifacts["person"]["sha256"]
    selected = phone["selected"]
    tp, fp, fn = (selected[name] for name in ("tp", "fp", "fn"))
    precision, recall, f1 = tp / (tp + fp), tp / (tp + fn), 2 * tp / (2 * tp + fp + fn)
    for name, actual in (("precision", precision), ("recall", recall), ("f1", f1)):
        assert math.isclose(selected["box_" + name], actual, rel_tol=1e-12)
    assert f1 < 0.8 and phone["independent_acceptance_set"] is False
    assert person["precision"] is person["recall"] is person["f1"] is None
    assert triage["model_use_admitted"] is False and triage["ready_for_training"] is False
    assert config["experimental_enabled"] is False and config["production_accepted"] is False
    assert all(config[name]["enabled"] is False for name in ("phone", "person", "head_pose", "eye"))
    assert config["livekit"]["automatic_dispatch_enabled"] is False
    report = {
        "verified_at": datetime.now(UTC).isoformat(),
        "status": "QUALIFICATION_BLOCKED_NO_MODEL_ACCEPTED",
        "artifacts": artifacts,
        "phone": {
            "development_precision": precision,
            "development_recall": recall,
            "development_f1": f1,
            "tp": tp,
            "fp": fp,
            "fn": fn,
            "independent_precision": None,
            "independent_recall": None,
            "independent_f1": None,
            "gate": "FAIL_DEVELOPMENT_BELOW_0.80_AND_NO_INDEPENDENT_RIGHTS_CLEARED_HOLDOUT",
            "blockers": [
                "Upstream training overlap unknown",
                "Fresh acceptance labels/rights unavailable",
            ],
        },
        "person": {
            "precision": None,
            "recall": None,
            "f1": None,
            "gate": "BLOCKED_NO_ADMITTED_INDEPENDENT_ANNOTATIONS",
            "provisional_images": triage["annotation_decisions"]["APPROVE"],
            "quarantined_images": triage["annotation_decisions"]["QUARANTINE"],
            "blockers": [
                "Individual source licenses unverified",
                "Exhaustive count/box labels unverified",
                "Subject/session leakage unknown",
                "No webcam-domain acceptance holdout",
            ],
        },
        "head_pose_and_gaze": {
            "geometry_passed": geometry["passed"],
            "geometry_total": geometry["total"],
            "human_directional_accuracy": None,
            "gate": "BLOCKED_NO_INDEPENDENT_DIRECTIONAL_LABELS",
            "blockers": [
                "Geometry bypasses face and landmark prediction",
                "No independently labeled calibrated directions/glasses/occlusions",
            ],
        },
        "experimental_detection_f1_required": 0.8,
        "desired_final_precision_recall_f1": 0.9,
        "models_enabled": False,
        "default_dispatch_enabled": False,
        "new_inference_or_training_run": False,
        "new_downloads": False,
        "sealed_test_pixels_opened": False,
    }
    target = root / "ml/reports/sprint25-model-qualification-audit-20261028.json"
    target.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report))


if __name__ == "__main__":
    main()
