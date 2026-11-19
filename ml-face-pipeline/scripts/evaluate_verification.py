"""Public controlled-dataset verification benchmark; no enrolled student access."""

import hashlib
import json
import time

import cv2
import numpy as np
import torch
from bootstrap import ROOT
from evaluate import stats

from neuroproctor_face.benchmark_data import Transfer
from neuroproctor_face.detection import YuNetDetector
from neuroproctor_face.evaluation import verification_metrics
from neuroproctor_face.identity import SFaceEmbedding

REPORT, LOCAL = ROOT / "reports/independent-v1", ROOT / ".local/independent-v1"


def eer(genuine, impostor):
    # Diagnostic ROC estimate only; this does not select the operational threshold.
    thresholds = np.r_[1.000001, np.unique(np.r_[genuine, impostor])[::-1], -1.000001]
    values = [
        (np.mean(np.asarray(impostor) >= t), np.mean(np.asarray(genuine) < t)) for t in thresholds
    ]
    index = int(np.argmin([abs(far - frr) for far, frr in values]))
    far, frr = values[index]
    return {
        "EER_nearest_empirical_operating_point": float((far + frr) / 2),
        "FAR_at_point": float(far),
        "FRR_at_point": float(frr),
        "method": (
            "Nearest empirical ROC crossing, no interpolation; not a chosen deployment threshold"
        ),
    }


def main():
    output = REPORT / "verification.json"
    if output.exists():
        raise ValueError("Preserve verification holdout results")
    protocol = {
        "source": (
            "Pointing04 publisher subject identities, public research data; no enrollment service"
        ),
        "development_subjects": [1, 2, 3, 4],
        "holdout_subjects": [11, 12, 13, 14, 15],
        "reference": "Each subject series-2 neutral image, excluded from probes",
        "genuine": "Every remaining same-subject selected series-2 frame",
        "impostor": (
            "Every available probe vs every other reference in the same subject-disjoint fold"
        ),
        "threshold_selection": "Development-only empirical maximum TAR under conditional FAR <=.01",
        "screening_targets": {"conditional_FAR_maximum": 0.01, "conditional_TAR_minimum": 0.95},
        "abstentions": (
            "Report failure-to-extract separately and count as genuine no"
            "nacceptance in end-to-end TAR"
        ),
        "training": False,
        "application_enabled": False,
    }
    frozen = REPORT / "verification-protocol.json"
    if frozen.exists() and json.loads(frozen.read_text()) != protocol:
        raise ValueError("Verification protocol changed")
    frozen.write_text(json.dumps(protocol, indent=2) + "\n", encoding="utf-8")
    # Preserve the exact publisher license beside the admitted local artifact.
    transfer = Transfer(64 * 1024, 60)
    license_data = transfer.fetch(
        (
            "https://raw.githubusercontent.com/opencv/opencv_zoo/48b10fa5"
            "05aeb51fbd127fc60a5c660040e823b7/models/face_recognition_sfa"
            "ce/LICENSE"
        ),
        maximum=32768,
    )
    (ROOT / "model_cards/licenses/SFACE_LICENSE").write_bytes(license_data)
    transfer.client.close()
    plan = json.loads((REPORT / "pointing04-selection.json").read_text())
    face_choice = json.loads((REPORT / "face-choice.json").read_text())
    torch.set_num_threads(2)
    cv2.setNumThreads(2)
    torch.cuda.set_per_process_memory_fraction(0.25)
    detector = YuNetDetector(
        ROOT / ".local/yunet.onnx",
        input_size=face_choice["input_size"],
        threshold=face_choice["threshold"],
        compiled=True,
    )
    start = time.perf_counter()
    backend = SFaceEmbedding(ROOT / ".local/sface.onnx", detector)
    startup = (time.perf_counter() - start) * 1000
    vectors, latencies, failures = {}, [], []
    try:
        for row in plan["records"]:
            path = LOCAL / row["relative_path"]
            if hashlib.sha256(path.read_bytes()).hexdigest() != row["sha256"]:
                raise ValueError("Verification benchmark image changed")
            rgb = cv2.cvtColor(cv2.imread(str(path)), cv2.COLOR_BGR2RGB)
            tick = time.perf_counter()
            try:
                vector = backend.embedding(rgb).astype(float, copy=True)
                norm = np.linalg.norm(vector)
                if vector.shape != (128,) or not np.isfinite(vector).all() or norm < 1e-12:
                    raise ValueError("Invalid actual SFace output")
                vectors[row["id"]] = vector / norm
            except (ValueError, RuntimeError, cv2.error) as error:
                failures.append({"id": row["id"], "reason": type(error).__name__})
            latencies.append((time.perf_counter() - tick) * 1000)
        data = {}
        for split in ["development", "holdout"]:
            rows = [r for r in plan["records"] if r["split"] == split]
            references = {
                r["subject"]: r["id"]
                for r in rows
                if r["tilt_up_degrees"] == r["pan_right_degrees"] == 0
            }
            genuine, impostor = [], []
            attempts = 0
            for row in rows:
                if row["id"] == references[row["subject"]]:
                    continue
                attempts += 1
                probe = vectors.get(row["id"])
                if probe is None:
                    continue
                for subject, reference in references.items():
                    if reference not in vectors:
                        continue
                    score = float(np.clip(np.dot(probe, vectors[reference]), -1, 1))
                    (genuine if subject == row["subject"] else impostor).append(score)
            data[split] = {
                "genuine_scores": genuine,
                "impostor_scores": impostor,
                "genuine_attempts": attempts,
                "impostor_attempts": attempts * (len(references) - 1),
                "reference_subjects": sorted(references),
            }
        development = data["development"]
        candidates = np.unique(
            np.r_[development["genuine_scores"], development["impostor_scores"], 1.0]
        )
        eligible = [
            verification_metrics(
                development["genuine_scores"], development["impostor_scores"], threshold=float(t)
            )
            for t in candidates
        ]
        eligible = [m for m in eligible if m["FAR"] <= 0.01]
        chosen = max(eligible, key=lambda m: (m["TAR"], -m["FAR"], m["threshold"]))
        report = {
            "protocol": protocol,
            "model": "OpenCV SFace 2021dec",
            "model_device": "cpu",
            "face_detector_device": detector.device,
            "startup_ms": startup,
            "latency_with_face_alignment": stats(latencies),
            "threshold_calibration": chosen,
            "folds": {},
            "extraction_failures": failures,
            "embedding_vectors_persisted": False,
            "production_accepted": False,
            "application_enabled": False,
        }
        for split, values in data.items():
            metric = verification_metrics(
                values["genuine_scores"], values["impostor_scores"], threshold=chosen["threshold"]
            )
            metric.update(eer(values["genuine_scores"], values["impostor_scores"]))
            metric.update(
                genuine_attempts=values["genuine_attempts"],
                impostor_attempts=values["impostor_attempts"],
                failure_to_extract_genuine_rate=1
                - len(values["genuine_scores"]) / values["genuine_attempts"],
                TAR_end_to_end_including_abstentions=sum(
                    v >= chosen["threshold"] for v in values["genuine_scores"]
                )
                / values["genuine_attempts"],
                reference_subjects=values["reference_subjects"],
            )
            report["folds"][split] = metric
        output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
        print(
            json.dumps({"threshold": chosen["threshold"], "holdout": report["folds"]["holdout"]}),
            flush=True,
        )
    finally:
        for vector in vectors.values():
            vector.fill(0)
        vectors.clear()
        detector.close()


if __name__ == "__main__":
    main()
