"""Save a compact, reproducible pass checkpoint without promoting any model."""

import hashlib
import json
from collections import defaultdict

import numpy as np
from optimization_head import LOCAL, OUT, ROOT, read, save

from neuroproctor_face.accuracy import detection_metrics


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    plan = read(OUT / "wider-selection.json")
    predictions = read(LOCAL / "face-final-scrfd-960-512-predictions.json")
    truth = {}
    for row in plan["records"]:
        valid, ignored = [], []
        for b in row["boxes_xywh_attributes"]:
            x, y, w, h = b[:4]
            if min(w, h) > 0:
                (ignored if b[7] else valid).append([x, y, x + w, y + h])
        truth[row["id"]] = {"valid": valid, "ignore": ignored}
    control = detection_metrics(truth, predictions, threshold=0.3)
    save(
        "face-control.json",
        {
            "threshold_frozen_before_final": 0.3,
            "metrics": control,
            "candidate_threshold": 0.35,
            "candidate_metrics": read(OUT / "face-final.json")["results"][0]["thresholds"]["0.35"],
            "interpretation": (
                "Diagnostic control only; no further selection/tuning on this opened cohort"
            ),
        },
    )
    # Do not interpret zero observed PAD errors as zero population risk.
    pad = read(OUT / "pad-final.json")
    by_subject = defaultdict(list)
    for row in pad["records"]:
        by_subject[row["subject"]].append(row)
    groups = list(by_subject.values())
    rng = np.random.default_rng(20261031)
    fte_samples = []
    for _ in range(2000):
        rows = [r for i in rng.integers(0, len(groups), len(groups)) for r in groups[i]]
        fte_samples.append(sum(r["score"] is None for r in rows) / len(rows))
    save(
        "pad-admission-and-limits.json",
        {
            "visual_review": (
                "Codex inspected one preselected bona-fide/attack image per each of14 "
                "publisher IDs; visible photograph presentations match directory "
                "labels; not per-frame truth adjudication"
            ),
            "review_contact_sheet": ".local/optimization-pass-01/pad-admission.jpg",
            "review_contact_sheet_sha256": sha(LOCAL / "pad-admission.jpg"),
            "held_out_publisher_IDs": len(groups),
            "FTE_identity_bootstrap95": np.quantile(fte_samples, [0.025, 0.975]).tolist(),
            "zero_scored_errors_not_population_guarantee": True,
            "missing_criteria": "No approved APCER/BPCER/ACER acceptance requirements",
            "limitations": [
                "Only photograph attacks",
                "Correlated frames and small cohort",
                "39 of136 held-out frames unavailable",
                "Private MiniFAS training overlap unverified",
                "Research-only data; no redistribution",
            ],
            "qualified": False,
            "application_enabled": False,
        },
    )
    save(
        "runtime-limitations.json",
        {
            "verification": (
                "A roughly20-minute scheduling/suspend gap inflated mean latency; "
                "NVML Unknown Error stopped the sampler partway. Preserve raw report, "
                "do not use its mean FPS/device peak as a capacity claim."
            ),
            "accuracy": (
                "All1085 image attempts completed;319 ValueErrors. Eight failed "
                "development frames inspected: multiple background faces trigger "
                "single-face refusal. No errors removed or threshold retuned."
            ),
            "face_first_attempt": (
                "Evaluation helper retained its original default REPORT path and "
                "failed before processing the new cohort. Fixed load binding; "
                "completed exactly one new-final inference."
            ),
            "gaze_candidate": {
                "model": "hysts/ptgaze-eth-xgaze-resnet18",
                "source": "https://huggingface.co/hysts/ptgaze-eth-xgaze-resnet18",
                "architecture": "11.2M-parameter ResNet18, independently trained on ETH-XGaze",
                "decision": (
                    "Do not download/run with raw face crops; publisher requires "
                    "metric normalized-camera input and inverse output transform"
                ),
                "next_prerequisite": (
                    "Pinned normalization implementation, real intrinsics/geometry, "
                    "development-only camera-axis parity; no GT pose/target supplied "
                    "to inference"
                ),
                "rights": (
                    "MIT author's weights; ETH research-data restrictions need "
                    "review; no commercial clearance"
                ),
            },
            "head": (
                "6DRepNet360 gives +.0041 development F1 but is slower with worse yaw "
                "MAE; reject replacement, keep existing model with pitch5 candidate "
                "only."
            ),
        },
    )
    progress = read(ROOT / "reports/optimization_progress.json")
    progress["status"] = "CHECKPOINTED_NOT_QUALIFIED"
    progress["priority"] = "head"
    progress["next_action"] = (
        "Fresh measured head-direction cohort first when accessible; prepare "
        "metric normalization for ETH-XGaze-trained ResNet18 on development only "
        "without reusing opened final sets"
    )
    progress["package"] = {
        "version": "0.3.0",
        "unchanged": True,
        "new_models_promoted": 0,
        "reason": (
            "No replacement cleared accuracy and compatibility qualification; no new "
            "wheel warranted"
        ),
    }
    progress["experiments"] = [
        {
            "id": "H01",
            "status": "PRESERVED_DEVELOPMENT_ONLY",
            "baseline_F1": 0.787126687965487,
            "best_F1": 0.9087546034953349,
            "choice": {
                "preprocessing": "api224",
                "margin": 0.15,
                "yaw": 20,
                "pitch": 5,
                "roll": 20,
                "axis_signs": [-1, 1, 1],
            },
            "rejected": ["author_test256", "linked_demo244"],
            "evidence": "head-preprocessing-development.json",
            "qualification": "No fresh representative measured directions available",
        },
        {
            "id": "H02",
            "status": "REJECTED_REPLACEMENT",
            "best_F1": 0.9128692139008718,
            "reason": "Only+.0041 dev F1; slower and yaw MAE worse",
            "evidence": "head360-development.json",
        },
        {
            "id": "F01",
            "status": "REJECTED",
            "best_F1": 0.8364688856729378,
            "reason": "Five inference calls and below cached960 development baseline",
            "evidence": "face-tiling-development.json",
        },
        {
            "id": "F02_F03",
            "status": "FAILED_FRESH_QUALIFICATION",
            "development_F1": 0.8528610354223434,
            "final_F1": 0.8121420389461625,
            "CI95": [0.7631943753039978, 0.8743662918335099],
            "final_images": 392,
            "final_faces": 3737,
            "control_F1": control["f1"],
            "evidence": "face-final.json",
            "reason": "Event-bootstrap lower bound<.80; no promotion",
        },
        {
            "id": "F04",
            "status": "REJECTED",
            "model": "RetinaFaceR34",
            "development_F1": 0.7851002865329514,
            "reason": "Below SCRFD on same72 development images",
            "evidence": "retina-development.json",
        },
        {
            "id": "G01",
            "status": "REJECTED",
            "reason": (
                "LOPO affine calibration helps one development person and severely harms the other"
            ),
            "evidence": "gaze-calibration-development.json",
        },
        {
            "id": "G02",
            "status": "CHECKPOINT_PREREQUISITE",
            "candidate": "ptgaze ETH-XGaze ResNet18",
            "reason": (
                "Metric camera normalization not supplied by raw-crop contract; no weights fetched"
            ),
            "evidence": "runtime-limitations.json",
        },
        {
            "id": "L01",
            "status": "REJECTED_REPLACEMENT",
            "baseline_six_point_NME": 0.03555465190781266,
            "flip_six_point_NME": 0.03525981226637794,
            "reason": "Tiny six-point gain for2x latency; no independent native68 evidence",
            "evidence": "landmark-flip-development.json",
        },
        {
            "id": "V01",
            "status": "FAILED_EXPANDED_SECURITY_EVALUATION",
            "development_identities": 64,
            "final_identities": 300,
            "metrics": read(OUT / "verification-final.json")["metrics"],
            "reason": (
                "End-to-end TAR49.9%<95%; background-face refusals retained; no "
                "weakening single-face authorization"
            ),
            "evidence": "verification-final.json",
        },
        {
            "id": "P01",
            "status": "MEASURED_NOT_QUALIFIED",
            "development_IDs": 5,
            "final_IDs": 9,
            "metrics": pad["metrics"],
            "reason": "No approved criteria;39/136 unavailable; photograph attacks only",
            "evidence": "pad-final.json",
        },
    ]
    progress["blockers"] = {
        "head": [
            "BIWI author403, officialHF loader only,6GB archive exceeds bounded pass",
            "UPNA download page has no dataset link",
            "Pointing04 onlyone unused identity08; roll/UNKNOWN coverage absent",
        ],
        "face": [
            "Two independent locally fresh cohorts miss event-bootstrap lower-bound gate",
            (
                "RetinaR34 and tiling weaker; further same-family searches have "
                "diminishing expected return"
            ),
            (
                "WIDER author validation exposure and identity overlap unprovable; "
                "exam domain still absent"
            ),
        ],
        "gaze": [
            "Current L2CS provenance unresolved and poor cross-person calibration",
            (
                "Next model requires validated metric normalization and fresh "
                "class-balanced camera-gaze data, including UP/UNKNOWN"
            ),
        ],
        "landmarks": [
            (
                "Existing full68 COFW already opened;300W publisher requires "
                "personal-data form; no fresh full68 truth admitted"
            )
        ],
        "verification": [
            "Full-frame cohort incompatible with single-face gate; no generalization pass",
            "A target-cropped LFW-only success would not qualify full-frame security",
            "No deployment/privacy/device/attack cohort",
        ],
        "pad": [
            "Approved numerical criteria absent",
            "Unscored frames, limited print attacks and source IDs; dataset/model restrictions",
        ],
    }
    artifacts = read(ROOT / "model_cards/artifacts.json")["artifacts"]
    links = {
        "face": "scrfd10g",
        "head": "6drepnet",
        "gaze": "l2cs-gaze360",
        "landmarks": "fan2d4",
        "verification": "SFace-2021dec",
        "pad": "MiniFASNetV2-2.7-80x80",
    }
    for module, artifact_id in links.items():
        artifact = next(a for a in artifacts if a["id"] == artifact_id)
        progress["current_best"][module]["artifact"] = {
            "path": artifact["path"],
            "sha256": artifact["sha256"],
        }
        progress["current_best"][module]["latest_pass_evidence"] = [
            e["evidence"]
            for e in progress["experiments"]
            if e["id"].startswith(
                {
                    "face": "F",
                    "head": "H",
                    "gaze": "G",
                    "landmarks": "L",
                    "verification": "V",
                    "pad": "P",
                }[module]
            )
        ]
        progress["current_best"][module]["qualified"] = False
    progress["current_best"]["verification"]["latest_expanded_result"] = read(
        OUT / "verification-final.json"
    )["metrics"]
    progress["current_best"]["pad"]["latest_diagnostic_result"] = pad["metrics"]
    progress["current_best"]["head"]["unqualified_development_profile"] = progress["experiments"][
        0
    ]["choice"]
    progress["compatibility"] = {
        "package_source": "Unchanged v0.3.0",
        "existing_public_contract": "Preserved",
        "new_prototypes": (
            "Strict CUDA weight loads and bbox/confidence/keypoints outputs executed; "
            "rejected candidates not packaged"
        ),
        "deployment": (
            "All exam flags remain disabled; human review and privacy/security "
            "controls still required"
        ),
    }
    progress["resource_notes"] = {
        "training": False,
        "new_weight_bytes": 94395273 + 88694520,
        "other_main_download_bytes": 45014355 + 188361424 + 26203175 + 1222717 + 7595919,
        "small_metadata_and_source_not_in_sum": True,
        "verification_timing_valid_for_capacity": False,
        "existing_combined_video_fps": "8.85â€“9.71 from v0.3.0; unchanged; no30-stream claim",
    }
    progress["integrity"] = read(OUT / "integrity-audit.json")
    for entry in progress["experiments"]:
        entry["evidence"] = "optimization-pass-01/" + entry["evidence"]
    (ROOT / "reports/optimization_progress.json").write_text(
        json.dumps(progress, indent=2) + "\n", encoding="utf-8"
    )
    save(
        "candidate-profiles.json",
        {
            "head_development_only": progress["experiments"][0]["choice"],
            "face_candidate_failed": {
                "input_size": 960,
                "maximum_detections": 512,
                "threshold": 0.35,
            },
            "qualification": False,
            "defaults_changed": False,
            "package_version": "0.3.0",
        },
    )
    print({"checkpoint": "saved", "control_F1": control["f1"], "promotions": 0}, flush=True)


if __name__ == "__main__":
    main()
