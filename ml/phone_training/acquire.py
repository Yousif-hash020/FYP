"""Bounded fresh Open Images subset acquisition. No Kaggle artifacts or model execution.

Run with the existing development interpreter (httpx), or install the isolated lock.
All downloads are public and fixed-host; metadata and per-image attribution are retained.
"""

import argparse
import base64
import csv
import hashlib
import json
import shutil
import time
from collections import defaultdict
from pathlib import Path

import httpx

from phone_training.data import CC_BY, canonical_hash, digest, phone_label, prepare
from phone_training.transfer_budget import TransferBudget

BASE = "https://storage.googleapis.com/openimages/"
SOURCES = {
    "classes": BASE + "v7/oidv7-class-descriptions-boxable.csv",
    "train_boxes": BASE + "v6/oidv6-train-annotations-bbox.csv",
    "train_labels": BASE + "v5/train-annotations-human-imagelabels-boxable.csv",
    "train_images": BASE + "2018_04/train/train-images-boxable-with-rotation.csv",
    "validation_boxes": BASE + "v5/validation-annotations-bbox.csv",
    "validation_labels": BASE + "v5/validation-annotations-human-imagelabels-boxable.csv",
    "validation_images": BASE + "2018_04/validation/validation-images-with-rotation.csv",
    "test_boxes": BASE + "v5/test-annotations-bbox.csv",
    "test_labels": BASE + "v5/test-annotations-human-imagelabels-boxable.csv",
    "test_images": BASE + "2018_04/test/test-images-with-rotation.csv",
}
HARD_NEGATIVES = {"Book", "Coffee cup", "Mug", "Drink", "Box", "Wallet", "Paper towel"}


def download(
    client: httpx.Client,
    url: str,
    path: Path,
    *,
    cap: int,
    disk_floor: int,
    budget: TransferBudget | None = None,
) -> dict:
    """ETag-bound range resume; independently check publisher Content-MD5 when present."""
    path.parent.mkdir(parents=True, exist_ok=True)
    evidence = path.with_suffix(path.suffix + ".receipt.json")
    if path.exists():
        receipt = json.loads(evidence.read_text(encoding="utf-8"))
        if receipt["url"] != url or receipt["sha256"] != digest(path):
            raise ValueError("Cached download does not match its acquisition receipt")
        return receipt
    head = client.head(url)
    head.raise_for_status()
    size = int(head.headers["content-length"])
    if size > cap or size < 1 or shutil.disk_usage(path.parent).free < size + disk_floor:
        raise ValueError("Download exceeds byte budget or free-space floor")
    part = path.with_suffix(path.suffix + ".part")
    identity = path.with_suffix(path.suffix + ".part.json")
    binding = {"url": url, "etag": head.headers.get("etag"), "size": size}
    offset = part.stat().st_size if part.exists() else 0
    if offset:
        if not binding["etag"] or json.loads(identity.read_text(encoding="utf-8")) != binding:
            raise ValueError("Partial download identity changed; use a new revision")
    else:
        identity.write_text(json.dumps(binding), encoding="utf-8")
    if offset > size:
        raise ValueError("Partial download exceeds source size")
    reservation = budget.reserve(size - offset) if budget is not None else None
    try:
        if offset < size:
            headers = {"Range": f"bytes={offset}-", "If-Range": binding["etag"]} if offset else {}
            started = time.monotonic()
            with client.stream("GET", url, headers=headers) as response:
                response.raise_for_status()
                if offset and (
                    response.status_code != 206
                    or not response.headers.get("content-range", "").startswith(f"bytes {offset}-")
                ):
                    raise ValueError("Server did not honor exact range resume")
                with part.open("ab" if offset else "wb") as stream:
                    for chunk in response.iter_bytes(1024 * 1024):
                        if offset + len(chunk) > size or time.monotonic() - started > 1800:
                            raise ValueError("Download size/time bound exceeded")
                        if budget is not None:
                            budget.charge(len(chunk), reservation=reservation)
                        stream.write(chunk)
                        offset += len(chunk)
                        if offset // (64 * 1024 * 1024) != (offset - len(chunk)) // (
                            64 * 1024 * 1024
                        ):
                            print(
                                json.dumps({"download": path.name, "bytes": offset, "total": size}),
                                flush=True,
                            )
            if offset != size:
                raise ValueError("Truncated download retained for bounded resume")
    finally:
        if budget is not None:
            budget.release(reservation)
    md5 = hashlib.md5(usedforsecurity=False)
    with part.open("rb") as stream:
        while chunk := stream.read(1024 * 1024):
            md5.update(chunk)
    md5_value = base64.b64encode(md5.digest()).decode()
    advertised = head.headers.get("content-md5")
    for value in head.headers.get("x-goog-hash", "").split(","):
        if value.strip().startswith("md5="):
            advertised = value.strip()[4:]
    if advertised and advertised != md5_value:
        raise ValueError("Publisher MD5 transport-integrity mismatch")
    receipt = {
        **binding,
        "sha256": digest(part),
        "bytes": size,
        "publisher_md5_matched": bool(advertised),
        "acquired_at_unix": time.time(),
    }
    # Publish receipt before final path, so an interruption never creates an unbound cache file.
    evidence.write_text(json.dumps(receipt, indent=2), encoding="utf-8")
    part.replace(path)
    print(json.dumps({"download_complete": path.name, "bytes": size}), flush=True)
    return receipt


def rows(path: Path):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        yield from csv.DictReader(stream)


def candidates(
    metadata: Path, split: str, phone_mid: str, hard_mids: set[str], seed: str, cap: int
):
    boxes: dict[str, list] = defaultdict(list)
    hard = set()
    for row in rows(metadata / f"{split}_boxes.csv"):
        if row["LabelName"] == phone_mid:
            boxes[row["ImageID"]].append(row)
        elif row["LabelName"] in hard_mids:
            hard.add(row["ImageID"])
    labels: dict[str, list] = defaultdict(list)
    for row in rows(metadata / f"{split}_labels.csv"):
        if row["LabelName"] == phone_mid:
            labels[row["ImageID"]].append(row)
    selected = []
    for image_id in sorted(set(boxes) | set(labels)):
        try:
            label = phone_label(boxes.get(image_id, []), labels.get(image_id, []), phone_mid)
        except ValueError:
            continue
        selected.append({"id": image_id, **label, "hard_negative": image_id in hard})
    result = []
    for presence in (True, False):
        pool = [row for row in selected if row["presence"] is presence]
        pool.sort(
            key=lambda row: (
                not row["hard_negative"] if not presence else False,
                hashlib.sha256(f"{seed}/{row['id']}".encode()).hexdigest(),
            )
        )
        result.extend(pool[: cap // 2])
    return result, {
        "phone_candidates": len(selected),
        "selected": len(result),
        "hard_negative_candidates": sum(r["hard_negative"] and not r["presence"] for r in selected),
    }


def acquire(root: Path, config: dict) -> Path:
    root.mkdir(parents=True, exist_ok=True)
    metadata = root / "metadata"
    metadata.mkdir(exist_ok=True)
    if (root / "raw-records.json").exists():
        return root / "raw-records.json"
    with httpx.Client(
        timeout=httpx.Timeout(60, connect=20),
        follow_redirects=False,
        headers={"Accept-Encoding": "identity"},
    ) as client:
        # HEAD the complete exact source list before downloading any large metadata.
        sizes = {}
        for key, url in SOURCES.items():
            response = client.head(url)
            response.raise_for_status()
            sizes[key] = int(response.headers["content-length"])
        if sum(sizes.values()) > config["max_metadata_bytes"]:
            raise ValueError("Full metadata plan exceeds approved byte envelope")
        receipts = {}
        for key, url in SOURCES.items():
            receipts[key] = download(
                client,
                url,
                metadata / f"{key}.csv",
                cap=sizes[key],
                disk_floor=config["minimum_free_disk_bytes"],
            )
        with (metadata / "classes.csv").open(encoding="utf-8", newline="") as stream:
            classes = {name: mid for mid, name in csv.reader(stream)}
        phone_mid = classes[config["positive_class"]]
        hard_mids = {mid for name, mid in classes.items() if name in HARD_NEGATIVES}
        output = []
        failures = []
        distributions = {}
        image_bytes = 0
        for split in ("train", "validation", "test"):
            selected, distributions[split] = candidates(
                metadata,
                split,
                phone_mid,
                hard_mids,
                config["seed"],
                config["max_candidates_per_split"],
            )
            wanted = {row["id"]: row for row in selected}
            attrs = {
                row["ImageID"]: row
                for row in rows(metadata / f"{split}_images.csv")
                if row["ImageID"] in wanted
            }
            target = config[f"target_{split}"]
            counts = {True: 0, False: 0}
            for image_id, label in wanted.items():
                # Take an audit reserve, bounded by candidate and byte envelopes.
                if (
                    counts[label["presence"]]
                    >= target["positive" if label["presence"] else "negative"] * 2
                ):
                    continue
                attr = attrs.get(image_id)
                if not attr or attr.get("License", "").replace("http://", "https://") != CC_BY:
                    failures.append({"id": image_id, "reason": "publisher_license_record_missing"})
                    continue
                if not attr.get("AuthorProfileURL") or not attr.get("OriginalLandingURL"):
                    failures.append({"id": image_id, "reason": "attribution_missing"})
                    continue
                # Only accept zero rotation: normalized boxes and CVDF image orientation must agree.
                if attr.get("Rotation") not in ("0", "0.0"):
                    failures.append({"id": image_id, "reason": "rotation_requires_review"})
                    continue
                relative = f"images/{split}/{image_id}.jpg"
                remaining = config["max_total_image_bytes"] - image_bytes
                if remaining <= 0:
                    raise ValueError("Acquired image bytes exhausted approved budget")
                url = f"https://open-images-dataset.s3.amazonaws.com/{split}/{image_id}.jpg"
                try:
                    receipt = download(
                        client,
                        url,
                        root / relative,
                        cap=min(config["max_image_bytes"], remaining),
                        disk_floor=config["minimum_free_disk_bytes"],
                    )
                except (ValueError, httpx.HTTPError) as exc:
                    failures.append({"id": image_id, "reason": type(exc).__name__})
                    continue
                image_bytes += receipt["bytes"]
                counts[label["presence"]] += 1
                output.append(
                    {
                        **label,
                        "official_split": split,
                        "split": split,
                        "relative_path": relative,
                        "author_id": attr["AuthorProfileURL"],
                        "source_url": attr["OriginalLandingURL"],
                        "attribution": attr,
                        "license_url": CC_BY,
                        "rights_evidence_sha256": canonical_hash(attr),
                        "license_check": "OFFICIAL_PER_IMAGE_RECORD_ORIGIN_NOT_RECHECKED",
                        "acquisition": receipt,
                    }
                )
    report = {
        "metadata": receipts,
        "image_bytes": image_bytes,
        "distributions": distributions,
        "failures": failures,
        "model_acceptance": "NOT_EVALUATED",
    }
    (root / "acquisition.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    raw = root / "raw-records.json"
    raw.write_text(json.dumps(output, indent=2), encoding="utf-8")
    return raw


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--config", type=Path, required=True)
    args = parser.parse_args()
    config = json.loads(args.config.read_text(encoding="utf-8"))
    raw = acquire(args.root, config)
    report = prepare(args.root, raw, args.root / "dataset.json")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
