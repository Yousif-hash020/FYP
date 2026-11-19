"""Subject-disjoint LFW diagnostic; no embeddings persisted or test tuning."""

import argparse
import hashlib
import time
from collections import defaultdict

import cv2
import numpy as np
import torch
from evaluate import Monitor, stats
from evaluate_verification_v2 import interval
from optimization_head import LOCAL, OUT, ROOT, V2, read, save

from neuroproctor_face.evaluation import verification_metrics
from neuroproctor_face.identity import SFaceEmbedding
from neuroproctor_face.scrfd import SCRFDDetector


def digest(value):
    return hashlib.sha256(value).hexdigest()


def prepare():
    import pyarrow.parquet as parquet

    if (OUT / "verification-selection.json").exists():
        raise ValueError("Preserve preregistration")
    source = LOCAL / "lfw.parquet"
    assert (
        digest(source.read_bytes())
        == "f0f046b07a3c59cc2bdaa218000948efc5c841b61e0e728022bd6274c3f5a69e"
    )
    rows = parquet.read_table(source).to_pylist()
    subjects = defaultdict(list)
    # Model-independent duplicate exclusion before selecting identities or splits.
    seen_bytes, seen_pixels, duplicates = set(), set(), []
    for row in sorted(rows, key=lambda r: r["filename"]):
        data = row["image"]["bytes"]
        image = cv2.imdecode(np.frombuffer(data, np.uint8), cv2.IMREAD_COLOR)
        if image is None:
            raise ValueError("Unreadable source image")
        byte_hash = digest(data)
        pixel_hash = digest(str(image.shape).encode() + image.tobytes())
        if byte_hash in seen_bytes or pixel_hash in seen_pixels:
            duplicates.append(row["filename"])
            continue
        seen_bytes.add(byte_hash)
        seen_pixels.add(pixel_hash)
        name = row["filename"]
        subject = name.rsplit("_", 1)[0]
        subjects[subject].append({"id": name, "subject": subject, "sha256": byte_hash})
    eligible = sorted(
        (s for s, images in subjects.items() if len(images) >= 2),
        key=lambda s: digest(("np-lfw-pass1-subject-" + s).encode()),
    )
    assert len(eligible) >= 364
    selected = []
    for index, subject in enumerate(eligible[:364]):
        images = sorted(
            subjects[subject], key=lambda r: digest(("np-lfw-image-" + r["id"]).encode())
        )[:5]
        for j, row in enumerate(images):
            selected.append(
                {**row, "split": "development" if index < 64 else "final", "reference": j == 0}
            )
    protocol = {
        "source": "bitmind/lfw@274dfbca8b2dc9c6d21ae80f8627c911222eb347",
        "source_sha256": digest(source.read_bytes()),
        "ground_truth": "Publisher filename identity, never inferred from embeddings",
        "development_identities": 64,
        "final_identities": 300,
        "reference": "One hash-selected image; up to four probes; no quality-based removal",
        "impostors": "Ten hash-selected other enrolled identities per probe",
        "selection": (
            "Max development TAR at empirical FAR<=.001; ties lower FAR then higher threshold"
        ),
        "control_threshold": 0.30482383182376965,
        "targets": {"FAR_max": 0.01, "TAR_end_to_end_min": 0.95},
        "failure_policy": (
            "All unavailable genuine pairs rejected in end-to-end TAR; "
            "FAR denominator scored attempts only; report FTE"
        ),
        "subject_bootstrap": (
            "2000 multinomial identity resamples; impostor weight n_probe*n_reference, "
            "genuine weight n_subject; percentile95"
        ),
        "freeze_before_inference": True,
        "scope": (
            "LFW noncommercial research diagnostic, "
            "not official 6000-pair protocol or exam-domain acceptance"
        ),
        "license": (
            "Mirror declares no license; original photographs retain rights; "
            "commercial and biometric deployment not cleared"
        ),
        "caveats": [
            "SFace training identity overlap unknown",
            "No identity demographic/device/attack stratification",
            "Public images do not authorize student enrollment",
        ],
        "duplicate_exclusions": duplicates,
        "embedding_storage": False,
        "application_enabled": False,
        "records": selected,
    }
    save("verification-selection.json", protocol)
    print(
        {"images": len(selected), "identities": 364, "duplicates_excluded": len(duplicates)},
        flush=True,
    )


def summarize(pairs, attempts, threshold):
    genuine = [r["score"] for r in pairs if r["genuine"]]
    impostor = [r["score"] for r in pairs if not r["genuine"]]
    metric = verification_metrics(genuine, impostor, threshold=threshold)
    metric.update(
        {
            "genuine_attempts": attempts,
            "genuine_FTE": 1 - len(genuine) / attempts,
            "TAR_end_to_end": sum(v >= threshold for v in genuine) / attempts,
            "FAR_Wilson95_pair_descriptive": interval(
                sum(v >= threshold for v in impostor), len(impostor)
            ),
            "FRR_Wilson95_pair_descriptive": interval(
                sum(v < threshold for v in genuine), len(genuine)
            ),
        }
    )
    return metric


def bootstrap(pairs, attempt_counts, threshold):
    subjects = sorted(attempt_counts)
    lookup = {s: i for i, s in enumerate(subjects)}
    probes = np.array([lookup[p["subject"]] for p in pairs])
    refs = np.array([lookup[p["reference_subject"]] for p in pairs])
    same = np.array([p["genuine"] for p in pairs])
    accepted = np.array([p["score"] >= threshold for p in pairs])
    counts = np.array([attempt_counts[s] for s in subjects])
    n = len(subjects)
    rng = np.random.default_rng(20261031)
    samples = []
    for _ in range(2000):
        w = rng.multinomial(n, np.full(n, 1 / n))
        weights = np.where(same, w[probes], w[probes] * w[refs])
        false_accepts = np.sum(weights * (~same & accepted))
        impostors = np.sum(weights * ~same)
        tar = np.sum(weights * (same & accepted)) / max(1, np.dot(w, counts))
        samples.append([false_accepts / max(1, impostors), tar])
    low, high = np.quantile(samples, [0.025, 0.975], axis=0)
    return {
        "FAR": [float(low[0]), float(high[0])],
        "TAR_end_to_end": [float(low[1]), float(high[1])],
        "warning": (
            "Percentile bootstrap cannot establish rare unseen-error risk when no errors observed"
        ),
    }


def evaluate():
    import pyarrow.parquet as parquet

    if (OUT / "verification-final.json").exists():
        raise ValueError("No final rerun or selection after final")
    plan = read(OUT / "verification-selection.json")
    data = {
        r["filename"]: r["image"]["bytes"]
        for r in parquet.read_table(LOCAL / "lfw.parquet").to_pylist()
    }
    if torch.cuda.mem_get_info()[0] < 1024**3:
        raise RuntimeError("GPU busy")
    torch.cuda.set_per_process_memory_fraction(0.45)
    torch.set_num_threads(2)
    cv2.setNumThreads(2)
    torch.cuda.reset_peak_memory_stats()
    monitor = Monitor()
    detector = SCRFDDetector(V2 / "scrfd-10g.onnx", input_size=640, threshold=0.3)
    backend = SFaceEmbedding(ROOT / ".local/sface.onnx", detector)
    vectors, failures, latency = {}, [], []
    try:
        for split in ["development", "final"]:
            rows = [r for r in plan["records"] if r["split"] == split]
            for row in rows:
                blob = data[row["id"]]
                assert digest(blob) == row["sha256"]
                rgb = cv2.cvtColor(
                    cv2.imdecode(np.frombuffer(blob, np.uint8), cv2.IMREAD_COLOR), cv2.COLOR_BGR2RGB
                )
                tick = time.perf_counter()
                try:
                    vector = backend.embedding(rgb).astype(float, copy=True)
                    if not np.isfinite(vector).all() or np.linalg.norm(vector) < 1e-12:
                        raise ValueError("Invalid vector")
                    vectors[row["id"]] = vector / np.linalg.norm(vector)
                    vector.fill(0)
                except (ValueError, RuntimeError, cv2.error) as error:
                    failures.append({"id": row["id"], "type": type(error).__name__})
                latency.append((time.perf_counter() - tick) * 1000)
            references = {r["subject"]: r["id"] for r in rows if r["reference"]}
            pairs, attempt_counts = [], defaultdict(int)
            for row in rows:
                if row["reference"]:
                    continue
                subject = row["subject"]
                attempt_counts[subject] += 1
                others = sorted(
                    (s for s in references if s != subject),
                    key=lambda s: digest(("np-lfw-impostor-" + row["id"] + s).encode()),
                )[:10]
                for other in [subject, *others]:
                    ref = references[other]
                    if row["id"] in vectors and ref in vectors:
                        pairs.append(
                            {
                                "probe": row["id"],
                                "subject": subject,
                                "reference_subject": other,
                                "score": float(
                                    np.clip(np.dot(vectors[row["id"]], vectors[ref]), -1, 1)
                                ),
                                "genuine": other == subject,
                            }
                        )
            if split == "development":
                genuine = [r["score"] for r in pairs if r["genuine"]]
                impostor = [r["score"] for r in pairs if not r["genuine"]]
                choices = [
                    verification_metrics(genuine, impostor, threshold=float(t))
                    for t in np.unique(np.r_[genuine, impostor, 1.0])
                ]
                choice = max(
                    (m for m in choices if m["FAR"] <= 0.001),
                    key=lambda m: (m["TAR"], -m["FAR"], m["threshold"]),
                )
                threshold = choice["threshold"]
                save("verification-choice.json", {**choice, "frozen_before_final_inference": True})
            metric = summarize(pairs, sum(attempt_counts.values()), threshold)
            control = summarize(pairs, sum(attempt_counts.values()), plan["control_threshold"])
            metric["identity_bootstrap95"] = bootstrap(pairs, attempt_counts, threshold)
            save(
                f"verification-{split}.json",
                {
                    "metrics": metric,
                    "v2_frozen_control": control,
                    "pairs": pairs,
                    "attempts_by_subject": dict(attempt_counts),
                    "subjects": len(references),
                    "embedding_vectors_persisted": False,
                    "production_accepted": False,
                },
            )
            print(
                {
                    "split": split,
                    **{
                        k: metric[k]
                        for k in ["FAR", "FRR", "TAR_end_to_end", "genuine_FTE", "threshold"]
                    },
                },
                flush=True,
            )
            for vector in vectors.values():
                vector.fill(0)
            vectors.clear()
        save(
            "verification-runtime.json",
            {
                "latency": stats(latency),
                "resources": monitor.close(),
                "peak_torch_allocated_bytes": torch.cuda.max_memory_allocated(),
                "extraction_failures": failures,
                "actual_face_device": detector.device,
                "embedding_device": "cpu",
                "vectors_persisted": False,
            },
        )
    finally:
        for vector in vectors.values():
            vector.fill(0)
        vectors.clear()
        detector.close()
        if monitor.thread.is_alive():
            monitor.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=["prepare", "evaluate"])
    {"prepare": prepare, "evaluate": evaluate}[parser.parse_args().action]()
