"""One frozen independent-source face stress test; no result-based reselection."""

import argparse
import csv
import hashlib
import io
import time
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor

import cv2
import httpx
import numpy as np
import torch
from compare_scale_fusion import fuse
from evaluate import Monitor, stats
from evaluate_resolution_resume import ResolutionSCRFD
from qualification4 import LOCAL, OUT, ROOT, V2, checkpoint, need_detail, read, save, sha

from neuroproctor_face.accuracy import detection_metrics
from neuroproctor_face.benchmark_data import Transfer
from neuroproctor_face.scrfd import SCRFDDetector


def csv_rows(name):
    return csv.DictReader(io.StringIO((LOCAL / name).read_text(encoding="utf-8")))


def boxes_for(rows, width, height):
    result = []
    for row in rows:
        coords = np.array([float(row[k]) for k in ["XMin", "YMin", "XMax", "YMax"]])
        if not np.isfinite(coords).all() or np.min(coords) < 0 or np.max(coords) > 1:
            raise ValueError("Nonfinite or out-of-range official normalized box")
        if coords[2] <= coords[0] or coords[3] <= coords[1]:
            raise ValueError("Nonpositive official box")
        result.append((coords * [width, height, width, height]).tolist())
    return result


def prepare():
    read(OUT / "openimages-admission-metadata.json")
    by_image = defaultdict(list)
    for row in csv_rows("validation-boxes.csv"):
        if row["LabelName"] == "/m/0dzct":
            by_image[row["ImageID"]].append(row)
    candidates, excluded = [], Counter()
    for row in csv_rows("validation-images.csv"):
        image_id = row["ImageID"]
        if image_id not in by_image:
            continue
        if any(int(b["IsGroupOf"]) or int(b["IsDepiction"]) for b in by_image[image_id]):
            excluded["group_or_depiction_task_outside_non_crowd_human_protocol"] += 1
            continue
        if row["License"].rstrip("/") != "https://creativecommons.org/licenses/by/2.0":
            # Original metadata may use http: both are same versioned CC declaration.
            if row["License"].rstrip("/") != "http://creativecommons.org/licenses/by/2.0":
                excluded["unsupported_or_missing_license"] += 1
                continue
        source = row.get("AuthorProfileURL", "").strip()
        if not source:
            excluded["missing_stable_source_group"] += 1
            continue
        candidates.append(
            {
                "id": image_id,
                "source_group": source,
                "attribution": row,
                "annotations": by_image[image_id],
            }
        )
    candidates.sort(
        key=lambda r: hashlib.sha256(("np-oi-face-pass04-" + r["id"]).encode()).hexdigest()
    )
    groups, seen_original, selected = Counter(), set(), []
    for row in candidates:
        original = row["attribution"].get("OriginalMD5", "")
        if original and original in seen_original:
            excluded["original_metadata_MD5_duplicate"] += 1
            continue
        if groups[row["source_group"]] >= 4:
            continue
        groups[row["source_group"]] += 1
        if original:
            seen_original.add(original)
        selected.append(row)
        if len(selected) == 240:
            break
    if len(selected) < 200 or len(groups) < 30:
        raise ValueError("Independent-source coverage admission failed; do not run final")
    save(
        "openimages-frozen-protocol.json",
        {
            "source": "Official OpenImagesV5 validation humanface boxes / CVDF validation JPEGs",
            "source_reference": "https://storage.googleapis.com/openimages/web/download_v7.html",
            "license_reference": "https://storage.googleapis.com/openimages/web/factsfigures_v7.html#licenses",
            "image_terms": (
                "Publisher CC BY2.0 declaration perimage retained in attribution; "
                "individual current Flickr licenses unverified; no biometric/student "
                "deployment permission inferred"
            ),
            "annotation_terms": "Google CC BY4.0",
            "images": len(selected),
            "source_groups": len(groups),
            "excluded_before_inference": dict(excluded),
            "scope": (
                "Positive whole images with nondepiction, nongroup face annotation. Not "
                "official OpenImages mAP, negative-image detection or NeuroProctor "
                "exam-domain qualification"
            ),
            "candidate": (
                "Predeclared conditional960+1536 scale-switch, cutoff32px,NMS.4, threshold.35"
            ),
            "control": "Frozen existingSCRFD960/.35/max512",
            "no_threshold_or_resize_grid_on_final": True,
            "missing_images": (
                "Retained as no predictions, all GT boxes countedmisses where dimensions "
                "available; any unresolved acquisition blocks qualification; no "
                "replacements"
            ),
            "duplicates": (
                "Recheck byte and exact decoded pixel against allowned earlier "
                "benchmarkmedia before inference; duplicates makecohortinadmissible, never"
                " choose byperformance"
            ),
            "statistics": (
                "2000 photographer/source-group bootstrapresamples, seed20261101; "
                "sourcegroups are not known identities or WIDER eventgroups. Report "
                "distinction ratherthanclaim unchanged eventgate proven"
            ),
            "numerical_screen": {"F1_min": 0.8, "source_cluster_CI95_lower_min": 0.8},
            "original_event_gate_not_automatically_satisfied": True,
            "upstream_pretraining_exposure_unproven": True,
            "frozen_before_image_acquisition_and_final_inference": True,
            "application_enabled": False,
            "records": selected,
        },
    )
    print({"frozen_images": len(selected), "source_groups": len(groups)}, flush=True)


def acquire(ranged=False, repair=False):
    plan = read(OUT / "openimages-frozen-protocol.json")
    transfer = Transfer(
        (16 if repair else 128 if ranged else 224) * 1024**2,
        120 if repair else 600,
        cache_directory=LOCAL / "image-ranges" if ranged else None,
    )
    folder = LOCAL / "openimages"
    folder.mkdir(exist_ok=True)
    previous = (
        {r["id"]: r for r in read(OUT / "openimages-files.json")["records"]} if repair else {}
    )

    def one(row):
        path = folder / (row["id"] + ".jpg")
        url = "https://open-images-dataset.s3.amazonaws.com/validation/" + row["id"] + ".jpg"
        try:
            reused = previous.get(row["id"])
            if reused and "error" not in reused and path.exists() and sha(path) == reused["sha256"]:
                return reused
            if ranged:
                response = None
                for attempt in range(3):
                    try:
                        # A fresh HEAD connection avoids stale pooled keepalives.
                        response = httpx.head(
                            url, headers={"Accept-Encoding": "identity"}, timeout=20
                        )
                        break
                    except httpx.TransportError:
                        if attempt == 2:
                            raise
                response.raise_for_status()
                size = int(response.headers["content-length"])
                if size > 2 * 1024**2:
                    raise ValueError("Image exceeds frozen acquisition size bound")
                expected_md5 = response.headers.get("etag", "").strip('"')
                existing = path.read_bytes() if path.exists() else b""
                if len(existing) != size or hashlib.md5(existing).hexdigest() != expected_md5:
                    blob = transfer.fetch(url, maximum=2 * 1024**2, byte_range=(0, size - 1))
                    if hashlib.md5(blob).hexdigest() != expected_md5:
                        raise ValueError("Official S3 object MD5 mismatch")
                    path.write_bytes(blob)
            elif not path.exists():
                path.write_bytes(transfer.fetch(url, maximum=2 * 1024**2))
            rgb = cv2.imread(str(path))
            if rgb is None or min(rgb.shape[:2]) < 32 or rgb.shape[0] > 2160 or rgb.shape[1] > 3840:
                raise ValueError("Invalid or unsupported image dimensions")
            return {
                "id": row["id"],
                "path": path.relative_to(LOCAL).as_posix(),
                "sha256": sha(path),
                "pixel_sha256": hashlib.sha256(str(rgb.shape).encode() + rgb.tobytes()).hexdigest(),
                "shape": list(rgb.shape),
                "bytes": path.stat().st_size,
                "url": url,
            }
        except Exception as error:
            return {"id": row["id"], "error": type(error).__name__ + ": " + str(error)[:150]}

    with ThreadPoolExecutor(8) as pool:
        files = list(pool.map(one, plan["records"]))
    # Hash all cached JPEG/PNG files once. Generated contact sheets are harmless
    # extra checks; path names never determine an exclusion based on accuracy.
    prior_sha, prior_pixel = set(), set()
    for path in (ROOT / ".local").rglob("*"):
        if path.is_relative_to(LOCAL) or path.suffix.lower() not in {".jpg", ".jpeg", ".png"}:
            continue
        prior_sha.add(sha(path))
        image = cv2.imread(str(path))
        if image is not None:
            prior_pixel.add(hashlib.sha256(str(image.shape).encode() + image.tobytes()).hexdigest())
    duplicates = [
        r["id"]
        for r in files
        if r.get("sha256") in prior_sha or r.get("pixel_sha256") in prior_pixel
    ]
    repeated = [
        k
        for k, v in Counter(r.get("pixel_sha256") for r in files if "error" not in r).items()
        if v > 1
    ]
    save(
        "openimages-files-repaired.json" if repair else "openimages-files.json",
        {
            "records": files,
            "transfer_bytes": transfer.charged,
            "duplicate_prior_ids": duplicates,
            "duplicate_within_pixel_hashes": repeated,
            "near_duplicate_or_identity_overlap_excluded": False,
            "range_retrieval": ranged,
            "qualification_admission": not duplicates
            and not repeated
            and not any("error" in r for r in files),
        },
    )
    print(
        {
            "downloaded": sum("error" not in r for r in files),
            "failed": sum("error" in r for r in files),
            "bytes": transfer.charged,
            "exact_prior_duplicates": len(duplicates),
        },
        flush=True,
    )


def final():
    plan = read(OUT / "openimages-frozen-protocol.json")
    repaired = OUT / "openimages-files-repaired.json"
    manifest = read(repaired if repaired.exists() else OUT / "openimages-files.json")
    if not manifest["qualification_admission"]:
        raise ValueError("Acquisition/duplicate admission failed; do not silently replace images")
    if (OUT / "face-openimages-final.json").exists():
        raise ValueError("Final already opened; no repeat")
    packed_audit = OUT / "openimages-packed-overlap-audit.json"
    if not packed_audit.exists():
        import pyarrow.parquet as parquet

        pixel_hashes = {r["pixel_sha256"] for r in manifest["records"]}
        byte_hashes = {r["sha256"] for r in manifest["records"]}
        packed = ROOT / ".local/optimization-pass-01/lfw.parquet"
        checked, overlaps = 0, 0
        for batch in parquet.ParquetFile(packed).iter_batches(batch_size=128, columns=["image"]):
            for item in batch.to_pylist():
                blob = item["image"]["bytes"]
                image = cv2.imdecode(np.frombuffer(blob, np.uint8), cv2.IMREAD_COLOR)
                if image is None:
                    raise ValueError("Invalid packed prior image; overlap audit incomplete")
                pixel_hash = hashlib.sha256(str(image.shape).encode() + image.tobytes()).hexdigest()
                overlaps += (
                    hashlib.sha256(blob).hexdigest() in byte_hashes or pixel_hash in pixel_hashes
                )
                checked += 1
        save(
            "openimages-packed-overlap-audit.json",
            {
                "packed_LFW_images_checked": checked,
                "exact_overlaps": overlaps,
                "packed_source_sha256": sha(packed),
                "scope": (
                    "Adds packedLFW to individual cachedJPEG/PNG checks; transformed/cropped "
                    "near-duplicates, rawotherarchives, video and identity/upstream exposure "
                    "remain unproven"
                ),
            },
        )
    if read(packed_audit)["exact_overlaps"]:
        raise ValueError("Packed prior-image overlap; do not qualify or replace selected photos")
    if torch.cuda.mem_get_info()[0] < 2100 * 1024**2:
        raise RuntimeError("GPU busy")
    torch.cuda.set_per_process_memory_fraction(0.45)
    torch.set_num_threads(2)
    cv2.setNumThreads(2)
    files = {r["id"]: r for r in manifest["records"]}
    base = SCRFDDetector(
        V2 / "scrfd-10g.onnx",
        input_size=960,
        threshold=0.05,
        maximum_detections=512,
        allow_cpu_fallback=False,
    )
    detail = ResolutionSCRFD(1536)
    truth, control, candidate, timings, costs, failures = {}, {}, {}, [], [], []
    monitor = Monitor()
    try:
        for row in plan["records"]:
            path = LOCAL / files[row["id"]]["path"]
            assert sha(path) == files[row["id"]]["sha256"]
            rgb = cv2.cvtColor(cv2.imread(str(path)), cv2.COLOR_BGR2RGB)
            truth[row["id"]] = {
                "valid": boxes_for(row["annotations"], rgb.shape[1], rgb.shape[0]),
                "ignore": [],
            }
            tick = time.perf_counter()
            try:
                first = base.detect(rgb)
                torch.cuda.synchronize()
                base_ms = (time.perf_counter() - tick) * 1000
                active = need_detail(first)
                second = fuse(first, detail.detect(rgb), "switch") if active else first
                torch.cuda.synchronize()
                costs.append(active)
                control[row["id"]], candidate[row["id"]] = first, second
                timings.append([base_ms, (time.perf_counter() - tick) * 1000])
            except (ValueError, RuntimeError, cv2.error) as error:
                control[row["id"]], candidate[row["id"]] = [], []
                failures.append({"id": row["id"], "cause": str(error)[:200]})
        results = {
            k: detection_metrics(truth, v, threshold=0.35)
            for k, v in [("control960", control), ("conditional_scale_switch", candidate)]
        }
        groups = defaultdict(list)
        for row in plan["records"]:
            groups[row["source_group"]].append(row["id"])
        # Cache image counts once; group bootstrap preserves matching and weights.
        image_counts = {}
        for name, predictions in [("control960", control), ("conditional_scale_switch", candidate)]:
            image_counts[name] = {}
            for image_id in truth:
                m = detection_metrics(
                    {image_id: truth[image_id]}, {image_id: predictions[image_id]}, threshold=0.35
                )
                image_counts[name][image_id] = [
                    m["true_positives"],
                    m["false_positives"],
                    m["false_negatives"],
                ]
        cluster_ci = {}
        for name, counts in image_counts.items():
            vectors = np.array(
                [np.sum([counts[k] for k in ids], axis=0) for ids in groups.values()]
            )
            rng = np.random.default_rng(20261101)
            totals = vectors[rng.integers(0, len(vectors), (2000, len(vectors)))].sum(1)
            f1 = 2 * totals[:, 0] / np.maximum(1, 2 * totals[:, 0] + totals[:, 1] + totals[:, 2])
            cluster_ci[name] = np.quantile(f1, [0.025, 0.975]).tolist()
        save(
            "face-openimages-final.json",
            {
                "images": len(truth),
                "source_groups": len(groups),
                "metrics": results,
                "source_cluster_bootstrap95": cluster_ci,
                "detail_calls": sum(costs),
                "latency_control": stats([v[0] for v in timings]),
                "latency_candidate": stats([v[1] for v in timings]),
                "resources": monitor.close(),
                "peak_torch_allocated_bytes_including_startup": torch.cuda.max_memory_allocated(),
                "actual_devices": [base.device, detail.device],
                "failures_counted_as_misses": failures,
                "source_group_numerical_screen": results["conditional_scale_switch"]["f1"] >= 0.8
                and cluster_ci["conditional_scale_switch"][0] >= 0.8,
                "original_event_confidence_gate_proven": False,
                "qualified": False,
                "application_enabled": False,
                "reason": (
                    "Independent-source stress evidence, not exam-domain or proven "
                    "identity/pretraining independence; photographer bootstrap is "
                    "explicitly distinct from original eventgate"
                ),
            },
        )
        (LOCAL / "face-openimages-predictions.json").write_text(
            __import__("json").dumps({"control": control, "candidate": candidate})
        )
        checkpoint(
            {
                "id": "F04_OPENIMAGES_FINAL",
                "status": "MEASURED_NO_PROMOTION",
                "F1": {k: v["f1"] for k, v in results.items()},
                "source_CI95": cluster_ci,
            },
            (
                "Do not tune the opened OpenImages cohort; update actual qualification "
                "decisions and handoff."
            ),
        )
        print(
            {
                "F1": {k: v["f1"] for k, v in results.items()},
                "source_CI95": cluster_ci,
                "detail_calls": sum(costs),
            },
            flush=True,
        )
    finally:
        base.close()
        detail.close()
        if monitor.thread.is_alive():
            monitor.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "action", choices=["prepare", "acquire", "acquire-ranged", "repair", "final"]
    )
    {
        "prepare": prepare,
        "acquire": acquire,
        "acquire-ranged": lambda: acquire(True),
        "repair": lambda: acquire(True, True),
        "final": final,
    }[parser.parse_args().action]()
