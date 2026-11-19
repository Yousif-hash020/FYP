"Paired development-only detector/alignment/embedding attribution, no new verdict."

import hashlib
import time
from collections import Counter

import cv2
import numpy as np
import torch
from evaluate import stats
from optimization_verification import bootstrap, summarize
from qualification4 import DATA, LOCAL, OLD, ROOT, V2, checkpoint, read, save, sha

from neuroproctor_face.detection import YuNetDetector
from neuroproctor_face.identity import SFaceEmbedding
from neuroproctor_face.scrfd import SCRFDDetector


def feature(backend, rgb, faces):
    "Same single-face/std8/finite checks; diagnostic proxies do not reject images."
    if len(faces) != 1:
        return None, {"cause": "NO_FACE" if not faces else "MULTIPLE_FACES", "faces": len(faces)}
    face = faces[0]
    points = np.asarray(face["keypoints"], np.float32)
    x1, y1, x2, y2 = face["bbox"]
    row = np.array([x1, y1, x2 - x1, y2 - y1, *points.ravel(), face["confidence"]], np.float32)
    detail = {
        "faces": 1,
        "bbox_min_pixels": float(min(x2 - x1, y2 - y1)),
        "eye_distance_pixels": float(np.linalg.norm(points[0] - points[1])),
        "eye_x_order_positive": bool(points[1, 0] > points[0, 0]),
    }
    try:
        aligned = backend.model.alignCrop(np.ascontiguousarray(rgb[:, :, ::-1]), row)
    except cv2.error as error:
        return None, {**detail, "cause": "ALIGNMENT_RUNTIME_ERROR", "error": str(error)[:100]}
    if aligned.shape != (112, 112, 3):
        return None, {**detail, "cause": "ALIGNMENT_SHAPE_ERROR"}
    detail.update(
        aligned_std=float(aligned.std()),
        laplacian_variance=float(
            cv2.Laplacian(cv2.cvtColor(aligned, cv2.COLOR_BGR2GRAY), cv2.CV_64F).var()
        ),
    )
    target = np.array(
        [
            [38.2946, 51.6963],
            [73.5318, 51.5014],
            [56.0252, 71.7366],
            [41.5493, 92.3655],
            [70.7299, 92.2041],
        ],
        np.float32,
    )
    matrix, _ = cv2.estimateAffinePartial2D(points, target, method=cv2.LMEDS)
    if matrix is not None:
        mapped = cv2.transform(points[None], matrix)[0]
        detail["landmark_similarity_residual_px_proxy"] = float(
            np.linalg.norm(mapped - target, axis=1).mean()
        )
    if detail["aligned_std"] < 8:
        return None, {**detail, "cause": "IMAGE_QUALITY_STD8_REFUSAL"}
    raw = None
    try:
        raw = backend.model.feature(aligned).reshape(-1).astype(float)
        norm = float(np.linalg.norm(raw))
        if not np.isfinite(raw).all() or norm < 1e-12:
            return None, {**detail, "cause": "EMBEDDING_INVALID"}
        detail.update(cause="AVAILABLE", embedding_norm=norm, embedding_size=int(raw.size))
        return raw / norm, detail
    except cv2.error as error:
        return None, {**detail, "cause": "EMBEDDING_RUNTIME_ERROR", "error": str(error)[:100]}
    finally:
        if raw is not None:
            raw.fill(0)


def cohort_images():
    import pyarrow.parquet as parquet

    lfw = ROOT / "reports/optimization-pass-01/verification-selection.json"
    plan = read(lfw)
    rows = [r for r in plan["records"] if r["split"] == "development"]
    path = ROOT / ".local/optimization-pass-01/lfw.parquet"
    assert sha(path) == plan["source_sha256"]
    blobs = {r["filename"]: r["image"]["bytes"] for r in parquet.read_table(path).to_pylist()}
    for row in rows:
        blob = blobs[row["id"]]
        assert hashlib.sha256(blob).hexdigest() == row["sha256"]
        yield (
            "LFW64",
            {**row, "is_reference": row["reference"]},
            cv2.cvtColor(
                cv2.imdecode(np.frombuffer(blob, np.uint8), cv2.IMREAD_COLOR), cv2.COLOR_BGR2RGB
            ),
        )
    rows = [r for r in read(OLD / "biwi-selection.json")["records"] if r["split"] == "development"]
    files = {r["id"]: r for r in read(OLD / "biwi-files.json")}
    for row in rows:
        path = DATA / files[row["pose"]]["path"]
        assert sha(path) == files[row["pose"]]["sha256"]
        yield (
            "BIWI4",
            {**row, "id": row["pose"]},
            cv2.cvtColor(cv2.imread(str(path)), cv2.COLOR_BGR2RGB),
        )


def describe_pairs(rows, vectors, threshold):
    refs = {r["subject"]: r["id"] for r in rows if r["is_reference"]}
    pairs, attempts = [], Counter()
    for row in rows:
        if row["is_reference"]:
            continue
        attempts[row["subject"]] += 1
        for subject, reference in refs.items():
            if row["id"] not in vectors or reference not in vectors:
                continue
            pairs.append(
                {
                    "probe": row["id"],
                    "subject": row["subject"],
                    "reference_subject": subject,
                    "genuine": subject == row["subject"],
                    "score": float(np.clip(vectors[row["id"]] @ vectors[reference], -1, 1)),
                }
            )
    metrics = summarize(pairs, sum(attempts.values()), threshold)
    metrics["identity_bootstrap95"] = bootstrap(pairs, dict(attempts), threshold)
    return metrics, pairs


def final_cached_attribution():
    "Scores only; no final image reinference, threshold choice or candidate scoring."
    final = read(OLD / "verification-biwi-final.json")
    cutoff = final["metrics"]["threshold"]
    false = [r for r in final["pairs"] if not r["genuine"] and r["score"] >= cutoff]
    identities = Counter(r["reference_subject"] for r in false)
    save(
        "verification-final-cached-attribution.json",
        {
            "false_accepts": len(false),
            "false_accept_reference_counts": dict(identities.most_common()),
            "false_accept_probe_identity_counts": dict(
                Counter(r["subject"] for r in false).most_common()
            ),
            "distinct_directed_impostor_identity_pairs_with_errors": len(
                {(r["subject"], r["reference_subject"]) for r in false}
            ),
            "calibration_scored_impostors": read(OLD / "verification-biwi-development.json")[
                "metrics"
            ]["impostor_pairs"],
            "diagnosis": (
                "Threshold selected on onlythree available of four development people "
                "and150 correlated impostor scores;0 observed errors cannot certify1% "
                "population FAR. Reference failures cause75 of78 unavailable genuine final"
                " attempts; no threshold fixes FTE"
            ),
            "new_final_inference": False,
            "new_final_threshold_selection": False,
            "failed_old_LFW_result_preserved": True,
        },
    )


def main():
    if torch.cuda.mem_get_info()[0] < 1400 * 1024**2:
        raise RuntimeError("GPU busy")
    torch.cuda.set_per_process_memory_fraction(0.45)
    torch.set_num_threads(2)
    cv2.setNumThreads(2)
    models = {
        "SCRFD640": SCRFDDetector(V2 / "scrfd-10g.onnx", input_size=640, threshold=0.3),
        "YuNet640": YuNetDetector(
            ROOT / ".local/yunet.onnx",
            input_size=640,
            threshold=0.7,
            compiled=True,
            allow_cpu_fallback=False,
        ),
    }
    backend = SFaceEmbedding(ROOT / ".local/sface.onnx", models["SCRFD640"])
    cached_biwi = read(DATA / "biwi-development-face-cache.json")
    data = list(cohort_images())
    results, review = {}, []
    try:
        for cohort in ["LFW64", "BIWI4"]:
            selected = [(row, rgb) for name, row, rgb in data if name == cohort]
            results[cohort] = {}
            for kind, detector in models.items():
                vectors, records, latency = {}, [], []
                try:
                    for row, rgb in selected:
                        tick = time.perf_counter()
                        faces = (
                            cached_biwi[row["id"]]
                            if cohort == "BIWI4" and kind == "SCRFD640"
                            else detector.detect(rgb)
                        )
                        vector, detail = feature(backend, rgb, faces)
                        if vector is not None:
                            vectors[row["id"]] = vector
                        latency.append((time.perf_counter() - tick) * 1000)
                        records.append(
                            {
                                "id": row["id"],
                                "subject": row["subject"],
                                "reference": row["is_reference"],
                                **detail,
                            }
                        )
                        if kind == "SCRFD640" and len(faces) > 1 and len(review) < 20:
                            tile = cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR)
                            for f in faces:
                                a, b, c, d = map(int, f["bbox"])
                                cv2.rectangle(tile, (a, b), (c, d), (0, 0, 255), 1)
                            tile = cv2.resize(tile, (300, 240))
                            cv2.putText(
                                tile,
                                f"{len(review):02d} {row['id'][:30]}",
                                (5, 16),
                                0,
                                0.4,
                                (0, 255, 255),
                                1,
                            )
                            review.append(tile)
                    controls = {}
                    pairs = []
                    for tag, cutoff in [
                        ("BIWI_frozen", 0.32928342652335696),
                        ("LFW_frozen", 0.4567063978872122),
                    ]:
                        controls[tag], pairs = describe_pairs(
                            [r for r, _ in selected], vectors, cutoff
                        )
                    quantiles = {}
                    for field in [
                        "aligned_std",
                        "laplacian_variance",
                        "eye_distance_pixels",
                        "landmark_similarity_residual_px_proxy",
                        "embedding_norm",
                    ]:
                        values = [r[field] for r in records if field in r]
                        quantiles[field] = (
                            np.quantile(values, [0, 0.25, 0.5, 0.75, 1]).tolist()
                            if values
                            else None
                        )
                    pair_causes = []
                    details = {r["id"]: r for r in records}
                    refs = {r["subject"]: r["id"] for r, _ in selected if r["is_reference"]}
                    for pair in pairs:
                        if pair["genuine"] and pair["score"] < 0.4567063978872122:
                            pair_causes.append(
                                {
                                    "probe": pair["probe"],
                                    "score": pair["score"],
                                    "probe_diagnostics": details[pair["probe"]],
                                    "reference_diagnostics": details[refs[pair["subject"]]],
                                }
                            )
                    results[cohort][kind] = {
                        "images": len(selected),
                        "identities": len(refs),
                        "causes": dict(Counter(r["cause"] for r in records)),
                        "records": records,
                        "fixed_threshold_controls": controls,
                        "latency": stats(latency),
                        "quantiles": quantiles,
                        "genuine_rejections_at_frozen_LFW_threshold": pair_causes,
                        "actual_detector_device": detector.device,
                    }
                finally:
                    for vector in vectors.values():
                        vector.fill(0)
                    vectors.clear()
        if review:
            blank = np.zeros_like(review[0])
            review.extend([blank] * ((-len(review)) % 4))
            cv2.imwrite(
                str(LOCAL / "verification-development-review.jpg"),
                np.vstack([np.hstack(review[i : i + 4]) for i in range(0, len(review), 4)]),
            )
        save(
            "verification-development-attribution.json",
            {
                "results": results,
                "embedding_vectors_persisted": False,
                "final_reinference": False,
                "policy_unchanged": (
                    "Exactlyone detected face, same112pxalignment/std8/finite embedding "
                    "conditions; no excluded attempt"
                ),
                "alignment_limit": (
                    "Residuals are internal5point similarity-fit proxies, not "
                    "independently annotated alignment accuracy"
                ),
                "experiment": (
                    "One alternative cached detector, identical paired development inputs,"
                    " two predeclared existing threshold controls; no new threshold "
                    "selection"
                ),
                "application_enabled": False,
            },
        )
        final_cached_attribution()
        checkpoint(
            {
                "id": "V04_ATTRIBUTION",
                "status": "MEASURED_DEVELOPMENT_ONLY",
                "causes": {c: {m: v["causes"] for m, v in d.items()} for c, d in results.items()},
            },
            (
                "Inspect development face-count review, retain failed finals, finalize "
                "rights/coverage and qualification decisions."
            ),
        )
        print(
            {
                c: {
                    m: {
                        "causes": v["causes"],
                        "controls": {
                            k: {a: b for a, b in q.items() if a in ["FAR", "FRR", "TAR_end_to_end"]}
                            for k, q in v["fixed_threshold_controls"].items()
                        },
                    }
                    for m, v in d.items()
                }
                for c, d in results.items()
            },
            flush=True,
        )
    finally:
        for model in models.values():
            model.close()


if __name__ == "__main__":
    main()
