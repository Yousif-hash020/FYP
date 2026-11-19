"""Freeze independent benchmark selections before any candidate inference."""

import argparse
import concurrent.futures
import hashlib
import io
import json
import re
import tarfile
import zipfile
from collections import defaultdict

from bootstrap import ROOT

from neuroproctor_face.benchmark_data import RemoteZip, Transfer

LOCAL = ROOT / ".local/independent-v1"
REPORT = ROOT / "reports/independent-v1"
REV = "db171f1b7fedf4d3453e81297ff02f9915356d19"
BASE = f"https://huggingface.co/datasets/CUHK-CSE/wider_face/resolve/{REV}/data/"


def save_json(path, value):
    path.write_text(json.dumps(value, indent=2) + "\n", encoding="utf-8")


def prepare_wider(transfer):
    annotation = transfer.fetch(BASE + "wider_face_split.zip", maximum=4 * 1024**2)
    if (
        hashlib.sha256(annotation).hexdigest()
        != "c7561e4f5e7a118c249e0a5c5c902b0de90bbf120d7da9fa28d99041f68a8a5c"
    ):
        raise ValueError("Publisher annotation archive hash mismatch")
    (LOCAL / "wider_face_split.zip").write_bytes(annotation)
    with zipfile.ZipFile(io.BytesIO(annotation)) as archive:
        text = archive.read("wider_face_split/wider_face_val_bbx_gt.txt").decode()
    lines = iter(text.splitlines())
    groups = defaultdict(list)
    for name in lines:
        number = int(next(lines))
        boxes = [list(map(int, next(lines).split())) for _ in range(max(1, number))]
        if number == 0:
            boxes = []
        groups[name.split("/")[0]].append({"id": name, "boxes_xywh_attributes": boxes})
    ordered_groups = sorted(
        groups, key=lambda g: hashlib.sha256(("np-independent-1" + g).encode()).hexdigest()
    )
    records = []
    for index, group in enumerate(ordered_groups):
        split = "development" if index < 12 else "holdout"
        count = 3 if split == "development" else 4
        selected = sorted(
            groups[group], key=lambda x: hashlib.sha256(x["id"].encode()).hexdigest()
        )[:count]
        records.extend({**r, "split": split, "group": group} for r in selected)
    plan = {
        "dataset": "WIDER_FACE_PUBLISHER_VALIDATION_SUBSET",
        "revision": REV,
        "license": "CC-BY-NC-ND-4.0; internal noncommercial research; no media redistribution",
        "annotation_origin": "publisher human bounding-box annotations",
        "selection_before_predictions": True,
        "training_images_used": False,
        "grouping": "event-disjoint development/holdout; subject identities not provided",
        "operating_point": (
            "existing threshold .7; AP50 separately from threshold .05 top-32 outputs"
        ),
        "iou": 0.5,
        "invalid_flag_policy": "ignore invalid boxes, unmatched overlapping detections ignored",
        "small_medium_large_original_pixels": [32, 96],
        "controlled_subset": (
            "exactly one valid face, min dimension >=80, clear/normal blur, no heavy occlusion"
        ),
        "records": records,
    }
    frozen = REPORT / "wider-selection.json"
    if frozen.exists() and json.loads(frozen.read_text()) != plan:
        raise ValueError("Refuse to change frozen independent selection")
    save_json(frozen, plan)
    remote = RemoteZip(transfer, BASE + "WIDER_val.zip", 362752168)
    folder = LOCAL / "wider"
    folder.mkdir(exist_ok=True)

    def acquire(record):
        path = folder / (hashlib.sha256(record["id"].encode()).hexdigest()[:24] + ".jpg")
        if not path.exists():
            path.write_bytes(remote.read("WIDER_val/images/" + record["id"]))
        return {
            "id": record["id"],
            "relative_path": path.relative_to(LOCAL).as_posix(),
            "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
            "bytes": path.stat().st_size,
        }

    with concurrent.futures.ThreadPoolExecutor(4) as pool:
        files = list(pool.map(acquire, records))
    save_json(REPORT / "wider-files.json", files)
    print(
        json.dumps(
            {
                "wider_images": len(files),
                "selection_sha256": hashlib.sha256(frozen.read_bytes()).hexdigest(),
            }
        ),
        flush=True,
    )


def prepare_pointing(transfer):
    # Public publisher serves HTTP; never disable HTTPS verification or submit personal data.
    url = "http://crowley-coutaz.fr/HeadPoseDataSet/HeadPoseImageDatabase.tar.gz"
    archive_path = LOCAL / "pointing04.tar.gz"
    if not archive_path.exists():
        archive_path.write_bytes(
            transfer.fetch(url, maximum=40 * 1024**2, byte_range=(0, 28512827))
        )
    records = []
    folder = LOCAL / "pointing04"
    folder.mkdir(exist_ok=True)
    pattern = re.compile(
        r"person(?P<subject>\d{2})(?P<series>[12])\d{2}(?P<tilt>[+-]\d+)(?P<pan>[+-]\d+)\.jpg$"
    )
    with tarfile.open(archive_path, "r:gz") as archive:
        for item in archive:
            match = pattern.search(item.name)
            if not match or not item.isfile() or item.size > 2 * 1024**2:
                continue
            subject = int(match["subject"])
            # Fixed separate people: no held-out person used to choose model/calibration.
            if subject not in [1, 2, 3, 4, 11, 12, 13, 14, 15] or match["series"] != "2":
                continue
            name = item.name.rsplit("/", 1)[-1]
            data = archive.extractfile(item).read()
            (folder / name).write_bytes(data)
            records.append(
                {
                    "id": name,
                    "subject": subject,
                    "series": 2,
                    "split": "development" if subject <= 4 else "holdout",
                    "tilt_up_degrees": int(match["tilt"]),
                    "pan_right_degrees": int(match["pan"]),
                    "relative_path": "pointing04/" + name,
                    "sha256": hashlib.sha256(data).hexdigest(),
                }
            )
    if not records:
        raise ValueError("No publisher head-pose filenames matched")
    save_json(
        REPORT / "pointing04-selection.json",
        {
            "dataset": "POINTING04_HEAD_POSE_IMAGE_DATABASE",
            "source": url,
            "declared_terms": "Any purpose provided Gourier, Hall and Crowley (2004) cited",
            "transport": (
                "publisher HTTP; publisher checksum unavailable; local integr"
                "ity recorded, authenticity limitation"
            ),
            "archive_sha256": hashlib.sha256(archive_path.read_bytes()).hexdigest(),
            "labels": "publisher controlled pan/tilt from filenames; no roll ground truth",
            "selection_before_predictions": True,
            "subject_disjoint": True,
            "direction_rule": (
                "pan>=20 RIGHT, pan<=-20 LEFT, else tilt>=15 UP, tilt<=-15 DOWN, else FORWARD"
            ),
            "neutral_calibration": (
                "same-subject series-2 supplied neutral frame, no class/angle"
                " threshold tuning on holdout"
            ),
            "records": records,
        },
    )
    print(json.dumps({"pointing_images": len(records)}), flush=True)


def main(only="both"):
    LOCAL.mkdir(exist_ok=True)
    REPORT.mkdir(exist_ok=True)
    transfer = Transfer(cache_directory=LOCAL / "transfer-cache")
    results = {}
    for name, operation in (("wider", prepare_wider), ("pointing04", prepare_pointing)):
        if only != "both" and only != name:
            continue
        try:
            operation(transfer)
            results[name] = "ACQUIRED"
        except Exception as error:
            results[name] = {"status": "FAILED", "reason": type(error).__name__ + ": " + str(error)}
            print(json.dumps({name: results[name]}), flush=True)
        save_json(
            REPORT / ("acquisition.json" if only == "both" else only + "-resumed-acquisition.json"),
            {
                "charged_bytes": transfer.charged,
                "limit_bytes": transfer.maximum_bytes,
                "results": results,
            },
        )
    transfer.client.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--only", choices=["both", "wider", "pointing04"], default="both")
    main(parser.parse_args().only)
