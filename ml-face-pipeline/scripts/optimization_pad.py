"""Bounded NUAA print-attack diagnostic, explicitly without approved PAD gates."""

import argparse
import concurrent.futures
import hashlib
import time
from collections import defaultdict

import cv2
import numpy as np
import torch
from evaluate import Monitor, stats
from optimization_head import LOCAL, OUT, ROOT, V2, read, save

from neuroproctor_face.benchmark_data import RemoteZip, Transfer
from neuroproctor_face.pad import MiniFASPad
from neuroproctor_face.scrfd import SCRFDDetector


def hashed(text):
    return hashlib.sha256(text.encode()).hexdigest()


def prepare():
    if (OUT / "pad-selection.json").exists():
        raise ValueError("Preserve frozen selection")
    groups = defaultdict(set)
    for label, folder in [("bona_fide", "ClientRaw"), ("attack", "ImposterRaw")]:
        for old_split in ["train", "test"]:
            kind = "client" if label == "bona_fide" else "imposter"
            lines = (LOCAL / f"pad-raw_{kind}_{old_split}_raw.txt").read_text().splitlines()
            for name in lines:
                name = name.replace("\\", "/")
                groups[(name.split("/")[0], label)].add(f"raw/{folder}/{name}")
    subjects = sorted(
        {s for s, _ in groups if (s, "bona_fide") in groups and (s, "attack") in groups},
        key=lambda s: hashed("np-nuaa-subject-" + s),
    )
    assert len(subjects) >= 10
    rows = []
    for index, subject in enumerate(subjects):
        for label in ["bona_fide", "attack"]:
            # Spread fixed hash-selected frames across the source sessions.
            sessions = defaultdict(list)
            for name in groups[(subject, label)]:
                session = name.split("/")[-1].split("_")[3]
                sessions[session].append(name)
            selected = []
            for session in sorted(sessions):
                selected.extend(
                    sorted(sessions[session], key=lambda n: hashed("np-nuaa-image-" + n))[:4]
                )
            for name in selected:
                rows.append(
                    {
                        "id": name,
                        "subject": subject,
                        "label": label,
                        "split": "development" if index < 5 else "final",
                    }
                )
    save(
        "pad-selection.json",
        {
            "records": rows,
            "development_subjects": subjects[:5],
            "final_subjects": subjects[5:],
            "subject_disjoint": True,
            "raw_images": True,
            "selection_before_inference": True,
            "protocol": "Custom subject-disjoint diagnostic, not publisher train/test replication",
            "threshold_selection": (
                "Minimum development ACER; tie lower APCER then lower threshold; "
                "no approved qualification criteria"
            ),
            "source": (
                "NUAA Photograph Imposter Database, publisher-linked original archive; "
                "research only, no redistribution"
            ),
            "attack_scope": (
                "Publisher photograph-imposter labels only; "
                "no replay, mask or other attack coverage"
            ),
            "pretraining_overlap_unknown": True,
            "approved_acceptance_criteria": None,
            "application_enabled": False,
        },
    )
    private = read(LOCAL / "pad-source-private.json")
    transfer = Transfer(64 * 1024**2, 600, cache_directory=LOCAL / "pad-transfer-cache")
    archive = RemoteZip(transfer, private["url"], private["size"])
    destination = LOCAL / "pad-images"
    destination.mkdir(exist_ok=True)

    def acquire(row):
        path = destination / (hashed(row["id"])[:24] + ".jpg")
        if not path.exists():
            path.write_bytes(archive.read(row["id"]))
        data = path.read_bytes()
        image = cv2.imdecode(np.frombuffer(data, np.uint8), cv2.IMREAD_COLOR)
        assert image is not None
        return {
            "id": row["id"],
            "path": path.relative_to(LOCAL).as_posix(),
            "sha256": hashlib.sha256(data).hexdigest(),
            "pixel_sha256": hashlib.sha256(str(image.shape).encode() + image.tobytes()).hexdigest(),
            "bytes": len(data),
        }

    try:
        with concurrent.futures.ThreadPoolExecutor(4) as pool:
            files = list(pool.map(acquire, rows))
        assert len({r["pixel_sha256"] for r in files}) == len(files), (
            "Duplicate image admission requires review"
        )
        save("pad-files.json", files)
        save(
            "pad-acquisition.json",
            {
                "images": len(files),
                "subjects": len(subjects),
                "charged_bytes": transfer.charged,
                "maximum_bytes": transfer.maximum_bytes,
                "duplicate_pixels": 0,
            },
        )
        print(
            {"images": len(files), "subjects": len(subjects), "bytes": transfer.charged}, flush=True
        )
    finally:
        transfer.client.close()


def metric(rows, threshold):
    attack = [r["score"] for r in rows if r["label"] == "attack" and r["score"] is not None]
    bona = [r["score"] for r in rows if r["label"] == "bona_fide" and r["score"] is not None]
    apcer = sum(s < threshold for s in attack) / len(attack) if attack else None
    bpcer = sum(s >= threshold for s in bona) / len(bona) if bona else None
    all_attack = [r for r in rows if r["label"] == "attack"]
    all_bona = [r for r in rows if r["label"] == "bona_fide"]
    attack_fte = sum(r["score"] is None for r in all_attack)
    bona_fte = sum(r["score"] is None for r in all_bona)
    return {
        "threshold": float(threshold),
        "APCER_scored": apcer,
        "BPCER_scored": bpcer,
        "ACER_scored": (apcer + bpcer) / 2 if attack and bona else None,
        "scored_attack": len(attack),
        "scored_bona_fide": len(bona),
        "attack_FTE": attack_fte,
        "bona_fide_FTE": bona_fte,
        "APCER_upper_counting_unavailable_as_errors": (
            (sum(s < threshold for s in attack) + attack_fte) / len(all_attack)
            if all_attack
            else None
        ),
        "BPCER_upper_counting_unavailable_as_errors": (
            (sum(s >= threshold for s in bona) + bona_fte) / len(all_bona) if all_bona else None
        ),
        "failures": sum(r["score"] is None for r in rows),
        "total": len(rows),
    }


def evaluate():
    if (OUT / "pad-final.json").exists():
        raise ValueError("Preserve final evidence")
    plan = read(OUT / "pad-selection.json")
    files = {r["id"]: r for r in read(OUT / "pad-files.json")}
    if torch.cuda.mem_get_info()[0] < 1024**3:
        raise RuntimeError("GPU busy")
    torch.cuda.set_per_process_memory_fraction(0.45)
    torch.set_num_threads(2)
    cv2.setNumThreads(2)
    torch.cuda.reset_peak_memory_stats()
    monitor = Monitor()
    detector = SCRFDDetector(V2 / "scrfd-10g.onnx", input_size=640, threshold=0.3)
    model = MiniFASPad(ROOT / ".local/minifas-v2.pth")
    latency = []
    try:
        for split in ["development", "final"]:
            scores = []
            for row in plan["records"]:
                if row["split"] != split:
                    continue
                path = LOCAL / files[row["id"]]["path"]
                assert hashlib.sha256(path.read_bytes()).hexdigest() == files[row["id"]]["sha256"]
                rgb = cv2.cvtColor(cv2.imread(str(path)), cv2.COLOR_BGR2RGB)
                tick = time.perf_counter()
                score, why = None, None
                try:
                    faces = detector.detect(rgb)
                    if len(faces) != 1:
                        raise ValueError("Single face required")
                    score = model.diagnose(rgb, faces[0]["bbox"])["raw_non_bona_fide_score"]
                except (ValueError, RuntimeError, cv2.error) as error:
                    why = type(error).__name__ + ": " + str(error)
                latency.append((time.perf_counter() - tick) * 1000)
                scores.append({**row, "score": score, "failure": why})
            if split == "development":
                thresholds = np.unique(
                    [0.0, 1.0, *[r["score"] for r in scores if r["score"] is not None]]
                )
                best = min(
                    (metric(scores, t) for t in thresholds),
                    key=lambda m: (m["ACER_scored"], m["APCER_scored"], m["threshold"]),
                )
                threshold = best["threshold"]
                save(
                    "pad-choice.json",
                    {
                        **best,
                        "frozen_before_final_inference": True,
                        "qualification_criteria_approved": False,
                    },
                )
            result = metric(scores, threshold)
            save(
                f"pad-{split}.json",
                {
                    "metrics": result,
                    "records": scores,
                    "qualified": False,
                    "application_enabled": False,
                    "reason": (
                        "No approved PAD acceptance criteria; "
                        "small correlated photograph-attack sample only"
                    ),
                    "calibrated_probabilities": False,
                },
            )
            print({"split": split, **result}, flush=True)
        save(
            "pad-runtime.json",
            {
                "latency_detector_plus_pad": stats(latency),
                "resources": monitor.close(),
                "peak_torch_allocated_bytes": torch.cuda.max_memory_allocated(),
                "detector_device": detector.device,
                "pad_device": model.device,
            },
        )
    finally:
        detector.close()
        model.close()
        if monitor.thread.is_alive():
            monitor.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=["prepare", "evaluate"])
    {"prepare": prepare, "evaluate": evaluate}[parser.parse_args().action]()
