"""Independent identity protocol on legitimate single-person BIWI inputs."""

import time
from collections import Counter

import cv2
import numpy as np
from evaluate import stats
from optimization3 import LOCAL, OUT, ROOT, checkpoint, read, save, sha
from optimization_verification import bootstrap, summarize

from neuroproctor_face.evaluation import verification_metrics
from neuroproctor_face.identity import SFaceEmbedding


def prepare():
    plan = read(OUT / "biwi-protocol.json")
    save(
        "verification-biwi-protocol.json",
        {
            "development_subjects": plan["development_subjects"],
            "final_subjects": plan["final_subjects"],
            "reference": (
                "Same frozen measured-neutral reference image per canonical identity; "
                "no reference probes; all25 probes retained including extreme head "
                "poses"
            ),
            "input": (
                "Whole raw RGB image; exact cached SCRFD640/.3 detections; no target "
                "crop or multi-face bypass"
            ),
            "threshold_selection": (
                "Max development TAR under empirical FAR<=.001, tie lower FAR then higher threshold"
            ),
            "controls": {"v2": 0.30482383182376965, "LFW": 0.4567063978872122},
            "point_gates": {"FAR_max": 0.01, "TAR_end_to_end_min": 0.95},
            "FTE": (
                "Failed probe/reference rejects genuine attempt in end-to-end "
                "denominator; FAR reported on scored impostors with availability "
                "explicit"
            ),
            "confidence": (
                "Identity bootstrap, pair Wilson descriptive; zero observed errors "
                "and16 identities do not certify rare population FAR"
            ),
            "data_rights": (
                "Original BIWI noncommercial research/education; supported "
                "face-verification research task in publisher card; no redistribution "
                "or deployment clearance"
            ),
            "frozen_before_final_verification": True,
            "model": (
                "Unchanged pinned SFace2021dec; CPU features with cached actual CUDA "
                "face detector outputs"
            ),
            "application_enabled": False,
        },
    )
    print(
        {"verification_protocol_frozen": True, "final_identities": len(plan["final_subjects"])},
        flush=True,
    )


def main(only=None):
    if (OUT / "verification-biwi-final.json").exists():
        raise ValueError("Do not rerun opened final identity evaluation")
    plan = read(OUT / "verification-biwi-protocol.json")
    rows = read(OUT / "biwi-selection.json")["records"]
    manifest = OUT / "biwi-files.json"
    if only == "development" and not manifest.exists():
        manifest = OUT / "biwi-development-files.json"
    files = {r["id"]: r for r in read(manifest)}
    if only == "final":
        threshold = read(OUT / "verification-biwi-choice.json")["threshold"]
    cv2.setNumThreads(2)

    class Cached:
        faces = []

        def detect(self, _rgb):
            return self.faces

    cached = Cached()
    backend = SFaceEmbedding(ROOT / ".local/sface.onnx", cached)
    vectors, failures, latency = {}, [], []
    try:
        for split in [only] if only else ["development", "final"]:
            selected = [r for r in rows if r["split"] == split]
            detections = read(LOCAL / f"biwi-{split}-face-cache.json")
            for row in selected:
                path = LOCAL / files[row["pose"]]["path"]
                assert sha(path) == files[row["pose"]]["sha256"]
                rgb = cv2.cvtColor(cv2.imread(str(path)), cv2.COLOR_BGR2RGB)
                cached.faces = detections[row["pose"]]
                value = None
                tick = time.perf_counter()
                try:
                    value = backend.embedding(rgb).astype(float, copy=True)
                    if not np.isfinite(value).all() or np.linalg.norm(value) < 1e-12:
                        raise ValueError("Invalid transient embedding")
                    vectors[row["pose"]] = value / np.linalg.norm(value)
                except (ValueError, RuntimeError, cv2.error) as error:
                    failures.append(
                        {
                            "id": row["pose"],
                            "split": split,
                            "cause": type(error).__name__ + ": " + str(error),
                        }
                    )
                finally:
                    if value is not None:
                        value.fill(0)
                latency.append((time.perf_counter() - tick) * 1000)
            references = {r["subject"]: r["pose"] for r in selected if r["is_reference"]}
            pairs, attempts = [], Counter()
            impostor_attempts = 0
            for row in selected:
                if row["is_reference"]:
                    continue
                attempts[row["subject"]] += 1
                for other, ref in references.items():
                    impostor_attempts += other != row["subject"]
                    if row["pose"] not in vectors or ref not in vectors:
                        continue
                    pairs.append(
                        {
                            "probe": row["pose"],
                            "subject": row["subject"],
                            "reference_subject": other,
                            "score": float(
                                np.clip(np.dot(vectors[row["pose"]], vectors[ref]), -1, 1)
                            ),
                            "genuine": other == row["subject"],
                        }
                    )
            if split == "development":
                genuine = [r["score"] for r in pairs if r["genuine"]]
                impostor = [r["score"] for r in pairs if not r["genuine"]]
                candidates = [
                    verification_metrics(genuine, impostor, threshold=float(t))
                    for t in np.unique(np.r_[genuine, impostor, 1.0])
                ]
                choice = max(
                    (r for r in candidates if r["FAR"] <= 0.001),
                    key=lambda r: (r["TAR"], -r["FAR"], r["threshold"]),
                )
                threshold = choice["threshold"]
                save("verification-biwi-choice.json", {**choice, "frozen_before_final": True})
            metrics = summarize(pairs, sum(attempts.values()), threshold)
            metrics["identity_bootstrap95"] = bootstrap(pairs, dict(attempts), threshold)
            metrics["impostor_attempts"] = impostor_attempts
            metrics["impostor_unavailable"] = impostor_attempts - metrics["impostor_pairs"]
            controls = {
                k: summarize(pairs, sum(attempts.values()), t) for k, t in plan["controls"].items()
            }
            result = {
                "metrics": metrics,
                "controls": controls,
                "subjects": len(references),
                "attempts_by_identity": dict(attempts),
                "failed_reference_identities": [
                    s for s, k in references.items() if k not in vectors
                ],
                "pairs": pairs,
                "embeddings_persisted": False,
                "qualified": False,
                "application_enabled": False,
                "point_gates_met": metrics["FAR"] <= 0.01 and metrics["TAR_end_to_end"] >= 0.95,
                "security_note": (
                    "This new compatible-input cohort diagnoses availability without "
                    "erasing failed300-identity LFW evidence;16 correlated identities "
                    "alone cannot establish deployment security"
                ),
            }
            save(f"verification-biwi-{split}.json", result)
            print(
                {
                    "split": split,
                    "identities": len(references),
                    "FAR": metrics["FAR"],
                    "FRR": metrics["FRR"],
                    "end2end_TAR": metrics["TAR_end_to_end"],
                    "FTE": metrics["genuine_FTE"],
                },
                flush=True,
            )
            for vector in vectors.values():
                vector.fill(0)
            vectors.clear()
        save(
            f"verification-biwi-runtime-{only or 'both'}.json",
            {
                "latency_CPU_feature_with_cached_detection_gate": stats(latency),
                "failures": failures,
                "additional_GPU_inference": 0,
                "detector_cache_source": (
                    "Same integrity-checked image, SCRFD640/.3 native output from "
                    "independent head evaluation"
                ),
                "embedding_vectors_persisted": False,
            },
        )
        checkpoint(
            {
                "id": "V04_" + (only or "BOTH").upper(),
                "status": "MEASURED_NOT_PROMOTED",
                "metrics": metrics,
                "identities": len(references),
                "evidence": f"optimization-pass-03/verification-biwi-{only or 'final'}.json",
            },
            (
                "Record independent security and head results, run regression checks, "
                "preserve disabled features and update the handoff without tuning "
                "final thresholds."
            ),
        )
    finally:
        for vector in vectors.values():
            vector.fill(0)
        vectors.clear()


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=["prepare", "evaluate", "development", "final"])
    {
        "prepare": prepare,
        "evaluate": main,
        "development": lambda: main("development"),
        "final": lambda: main("final"),
    }[parser.parse_args().action]()
