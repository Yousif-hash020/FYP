"""Dedicated development calibration and fresh identity security measurements."""

import time

import cv2
import numpy as np
import torch
from evaluate import stats
from evaluate_verification import eer
from study_v2 import DATA1, LOCAL, REPORT, ROOT, V1, assert_v1, load, save, sha

from neuroproctor_face.evaluation import verification_metrics
from neuroproctor_face.identity import SFaceEmbedding
from neuroproctor_face.scrfd import SCRFDDetector


def interval(k, n):
    # Wilson descriptive pair interval, not independent-population identity evidence.
    p = k / n
    z = 1.959963984540054
    c = (p + z * z / (2 * n)) / (1 + z * z / n)
    h = z * np.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / (1 + z * z / n)
    return [max(0.0, c - h), min(1.0, c + h)]


def main():
    assert_v1()
    if (REPORT / "verification-final.json").exists():
        raise ValueError("Preserve final verification")
    if torch.cuda.mem_get_info()[0] < 1024**3:
        raise RuntimeError("GPU busy")
    torch.set_num_threads(2)
    cv2.setNumThreads(2)
    protocol = {
        "model": "SFace2021dec, CPU features, GPU SCRFD alignment",
        "development_subjects": [1, 2, 3, 4, 5, 6],
        "fresh_final_subjects": [7, 9, 10],
        "reference": "series2 neutral, excluded from probes; no real students",
        "selection": (
            "maximum development TAR under empirical FAR<=.001; tie lower "
            "FAR then higher threshold; no test tuning"
        ),
        "targets": {"FAR_max": 0.01, "TAR_end_to_end_min": 0.95},
        "FTE": (
            "separate from scored FAR/FRR; unavailable genuine probes rejected in end-to-end TAR"
        ),
        "pair_interval": (
            "Wilson descriptive only; correlated pairs and three final "
            "identities cannot establish population security"
        ),
        "embedding_storage": False,
        "application_enabled": False,
    }
    save("verification-protocol.json", protocol)
    rows = []
    for r in load("pointing04-selection.json", V1)["records"]:
        if r["split"] == "development":
            rows.append(
                {
                    "id": r["id"],
                    "subject": r["subject"],
                    "split": "development",
                    "path": DATA1 / r["relative_path"],
                    "sha256": r["sha256"],
                    "neutral": r["pan_right_degrees"] == r["tilt_up_degrees"] == 0,
                }
            )
    rows.extend(
        {**r, "path": LOCAL / r["path"], "neutral": r["tilt"] == r["pan"] == 0}
        for r in load("pointing-selection.json")["records"]
    )
    detector = SCRFDDetector(LOCAL / "scrfd-10g.onnx", input_size=640, threshold=0.3)
    backend = SFaceEmbedding(ROOT / ".local/sface.onnx", detector)
    vectors = {}
    latency = []
    failures = []
    data = {}
    try:
        for split in ["development", "final"]:
            selected = [r for r in rows if r["split"] == split]
            for row in selected:
                if sha(row["path"]) != row["sha256"]:
                    raise ValueError("Identity benchmark hash changed")
                rgb = cv2.cvtColor(cv2.imread(str(row["path"])), cv2.COLOR_BGR2RGB)
                tick = time.perf_counter()
                try:
                    v = backend.embedding(rgb).astype(float, copy=True)
                    if not np.isfinite(v).all() or np.linalg.norm(v) < 1e-12:
                        raise ValueError("Invalid embedding")
                    vectors[row["id"]] = v / np.linalg.norm(v)
                    v.fill(0)
                except (ValueError, RuntimeError, cv2.error):
                    failures.append(row["id"])
                latency.append((time.perf_counter() - tick) * 1000)
            refs = {r["subject"]: r["id"] for r in selected if r["neutral"]}
            genuine, impostor = [], []
            pairs = []
            attempts = 0
            for row in selected:
                if row["neutral"]:
                    continue
                attempts += 1
                if row["id"] not in vectors:
                    continue
                for subject, ref in refs.items():
                    if ref not in vectors:
                        continue
                    value = float(np.clip(np.dot(vectors[row["id"]], vectors[ref]), -1, 1))
                    (genuine if subject == row["subject"] else impostor).append(value)
                    pairs.append(
                        {
                            "probe": row["id"],
                            "subject": row["subject"],
                            "reference_subject": subject,
                            "score": value,
                            "genuine": subject == row["subject"],
                        }
                    )
            if split == "development":
                thresholds = np.unique(np.r_[genuine, impostor, 1.0])
                candidates = [
                    verification_metrics(genuine, impostor, threshold=float(t)) for t in thresholds
                ]
                selected_metrics = max(
                    (m for m in candidates if m["FAR"] <= 0.001),
                    key=lambda m: (m["TAR"], -m["FAR"], m["threshold"]),
                )
                threshold = selected_metrics["threshold"]
                save(
                    "verification-choice.json",
                    {**selected_metrics, "frozen_before_final_identity_inference": True},
                )
            metric = verification_metrics(genuine, impostor, threshold=threshold)
            metric.update(eer(genuine, impostor))
            metric.update(
                {
                    "attempts": attempts,
                    "genuine_FTE": 1 - len(genuine) / attempts,
                    "TAR_end_to_end": sum(v >= threshold for v in genuine) / attempts,
                    "subjects": sorted(refs),
                    "FAR_pair_Wilson95_descriptive": interval(
                        sum(v >= threshold for v in impostor), len(impostor)
                    ),
                    "FRR_pair_Wilson95_descriptive": interval(
                        sum(v < threshold for v in genuine), len(genuine)
                    ),
                    "score_distribution": {
                        "genuine_quantiles": np.quantile(
                            genuine, [0, 0.01, 0.05, 0.5, 0.95, 1]
                        ).tolist(),
                        "impostor_quantiles": np.quantile(
                            impostor, [0, 0.01, 0.05, 0.5, 0.95, 1]
                        ).tolist(),
                    },
                    "pairs": pairs,
                }
            )
            data[split] = metric
            save(
                f"verification-{split}.json",
                {
                    "protocol": protocol,
                    "metrics": metric,
                    "embedding_vectors_persisted": False,
                    "production_accepted": False,
                },
            )
        save(
            "verification-runtime.json",
            {
                "latency": stats(latency),
                "extraction_failures": failures,
                "face_device": detector.device,
                "feature_device": "cpu",
                "model_sha256": sha(ROOT / ".local/sface.onnx"),
                "genuine_reference_failures": [
                    r["id"] for r in rows if r["neutral"] and r["id"] not in vectors
                ],
            },
        )
        print(
            {
                k: {
                    m: v
                    for m, v in row.items()
                    if m in {"FAR", "FRR", "TAR", "TAR_end_to_end", "genuine_FTE", "threshold"}
                }
                for k, row in data.items()
            },
            flush=True,
        )
    finally:
        for vector in vectors.values():
            vector.fill(0)
        vectors.clear()
        detector.close()


if __name__ == "__main__":
    main()
