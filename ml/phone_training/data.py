"""Reproducible Open Images auditing; missing annotations never imply a negative."""

import hashlib
import json
import math
from collections import Counter
from pathlib import Path
from typing import Any

SPLITS = ("train", "validation", "test")
CC_BY = "https://creativecommons.org/licenses/by/2.0/"


def digest(path: Path) -> str:
    result = hashlib.sha256()
    with path.open("rb") as stream:
        while chunk := stream.read(1024 * 1024):
            result.update(chunk)
    return result.hexdigest()


def canonical_hash(value: Any) -> str:
    return hashlib.sha256(
        json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()
    ).hexdigest()


def safe_path(root: Path, relative: str) -> Path:
    if not isinstance(relative, str) or any(c in relative for c in ("\\", ":", "\0")):
        raise ValueError("Noncanonical dataset path")
    parts = relative.split("/")
    if any(p in ("", ".", "..") for p in parts):
        raise ValueError("Noncanonical dataset path")
    root = root.resolve(strict=True)
    result = root
    for part in parts:
        result /= part
        if result.is_symlink():
            raise ValueError("Symlink dataset paths are forbidden")
    if not result.resolve().is_relative_to(root):
        raise ValueError("Dataset path escapes its root")
    return result


def phone_label(boxes: list[dict], labels: list[dict], phone_mid: str) -> dict:
    """Use explicit human absence; reject contradictions and ambiguous phone boxes."""
    present = False
    absent = False
    for row in labels:
        if row["LabelName"] != phone_mid or row["Source"] not in (
            "verification",
            "crowdsource-verification",
        ):
            continue
        present |= row["Confidence"] == "1"
        absent |= row["Confidence"] == "0"
    selected = [row for row in boxes if row["LabelName"] == phone_mid]
    if absent and (present or selected):
        raise ValueError("Contradictory phone presence/absence")
    if not selected:
        if not absent:
            raise ValueError("Unannotated phone absence is not a negative")
        return {"boxes": [], "presence": False, "label_basis": "human_verified_absence"}
    result = []
    for box in selected:
        if box.get("IsGroupOf", "0") != "0" or box.get("IsDepiction", "0") != "0":
            raise ValueError("Group/depiction boxes need separate annotation review")
        coords = [float(box[k]) for k in ("XMin", "YMin", "XMax", "YMax")]
        if not all(math.isfinite(x) and 0 <= x <= 1 for x in coords):
            raise ValueError("Invalid normalized box coordinate")
        if coords[0] >= coords[2] or coords[1] >= coords[3]:
            raise ValueError("Empty or inverted box")
        result.append(coords)
    if len({tuple(b) for b in result}) != len(result):
        raise ValueError("Duplicate annotation boxes")
    return {"boxes": result, "presence": True, "label_basis": "publisher_human_boxes"}


def assign_split(record: dict, seed: str) -> str:
    """Preserve publisher splits; audit_records quarantines crossing author groups."""
    if record["official_split"] == "test":
        return "test"
    if record["official_split"] == "validation":
        return "validation"
    if record["official_split"] != "train":
        raise ValueError("Unknown official split")
    return "train"


def audit_records(records: list[dict], *, hamming_threshold: int = 6) -> tuple[list[dict], dict]:
    """Conservatively quarantine entire leaking/duplicate groups before training.

    The publisher author is a grouping proxy, not a verified subject/session identity.
    Unknown subject/session metadata must remain explicitly unknown in reporting.
    """
    if not 0 <= hamming_threshold <= 16 or not 3 <= len(records) <= 10_000:
        raise ValueError("Invalid audit bounds")
    ids = set()
    group_splits: dict[tuple[str, str], set[str]] = {}
    rejected: dict[str, list[str]] = {}
    for row in records:
        key = row["id"]
        if key in ids:
            raise ValueError("Duplicate image ID")
        ids.add(key)
        if row["split"] not in SPLITS:
            raise ValueError("Unknown split")
        reasons = []
        boxes = row.get("boxes")
        if not isinstance(boxes, list) or any(
            not isinstance(box, list)
            or len(box) != 4
            or any(
                type(x) not in (int, float) or not math.isfinite(x) or not 0 <= x <= 1 for x in box
            )
            or not (box[0] < box[2] and box[1] < box[3])
            for box in (boxes if isinstance(boxes, list) else [])
        ):
            reasons.append("invalid_box_geometry")
        elif len({tuple(box) for box in boxes}) != len(boxes):
            reasons.append("duplicate_annotation_boxes")
        if row.get("license_url") != CC_BY or not row.get("rights_evidence_sha256"):
            reasons.append("license_not_verified")
        if not row.get("author_id") or not row.get("source_url"):
            reasons.append("missing_source_group")
        if type(row.get("presence")) is not bool or bool(row.get("boxes")) != row["presence"]:
            reasons.append("label_presence_mismatch")
        if not row.get("presence") and row.get("label_basis") != "human_verified_absence":
            reasons.append("absence_not_verified")
        for field in ("author_id", "source_url", "sha256", "pixel_sha256"):
            value = row.get(field)
            if value:
                group_splits.setdefault((field, value), set()).add(row["split"])
        if reasons:
            rejected[key] = reasons
    leaking = {key for key, splits in group_splits.items() if len(splits) > 1}
    for row in records:
        if any(
            (field, row.get(field)) in leaking
            for field in ("author_id", "source_url", "sha256", "pixel_sha256")
        ):
            rejected.setdefault(row["id"], []).append("cross_split_source_or_content")
    # A bounded initial subset makes this conservative O(n^2) scan inexpensive.
    # Near duplicates are rejected across ALL splits rather than assigned conveniently.
    for i, left in enumerate(records):
        for right in records[i + 1 :]:
            near = left["pixel_sha256"] == right["pixel_sha256"]
            near |= (
                int(left["dhash"], 16) ^ int(right["dhash"], 16)
            ).bit_count() <= hamming_threshold
            if near:
                rejected.setdefault(left["id"], []).append("duplicate_or_near_duplicate")
                rejected.setdefault(right["id"], []).append("duplicate_or_near_duplicate")
    accepted = sorted((r for r in records if r["id"] not in rejected), key=lambda r: r["id"])
    counts = {
        split: dict(
            Counter(
                "positive" if r["presence"] else "negative" for r in accepted if r["split"] == split
            )
        )
        for split in SPLITS
    }
    return accepted, {
        "schema_version": "1",
        "input_count": len(records),
        "usable_count": len(accepted),
        "counts": counts,
        "rejected": rejected,
        "independent_label_review": "NOT_PERFORMED",
        "subject_session_identity": "UNKNOWN_PUBLISHER_AUTHOR_PROXY_ONLY",
        "webcam_domain_validation": "NOT_PERFORMED",
        "model_acceptance": "NOT_EVALUATED",
    }


def inspect_image(path: Path) -> dict:
    """Decode locally, bound pixels, hash RGB pixels, detect near duplicates."""
    from PIL import Image

    if path.stat().st_size > 8 * 1024 * 1024:
        raise ValueError("Image exceeds byte limit")
    with Image.open(path) as image:
        if image.format not in ("JPEG", "PNG") or image.width * image.height > 20_000_000:
            raise ValueError("Unsupported image format or dimensions")
        image.load()
        rgb = image.convert("RGB")
        if min(rgb.size) < 64:
            raise ValueError("Image resolution is below the audit floor")
        gray = list(rgb.convert("L").resize((9, 8)).getdata())
        bits = [gray[y * 9 + x] > gray[y * 9 + x + 1] for y in range(8) for x in range(8)]
        fingerprint = sum(int(bit) << i for i, bit in enumerate(bits))
        return {
            "width": rgb.width,
            "height": rgb.height,
            "sha256": digest(path),
            "pixel_sha256": hashlib.sha256(
                f"{rgb.width}x{rgb.height}:".encode() + rgb.tobytes()
            ).hexdigest(),
            "dhash": f"{fingerprint:016x}",
            "bytes": path.stat().st_size,
        }


def prepare(root: Path, raw_records: Path, output: Path) -> dict:
    if output.exists():
        raise ValueError("Preparation output already exists; use a new dataset revision")
    rows = json.loads(raw_records.read_text(encoding="utf-8"))
    for row in rows:
        row.update(inspect_image(safe_path(root, row["relative_path"])))
    accepted, report = audit_records(rows)
    if any(
        not report["counts"][split].get(label)
        for split in SPLITS
        for label in ("positive", "negative")
    ):
        output.parent.mkdir(parents=True, exist_ok=True)
        output.with_suffix(".rejected.json").write_text(
            json.dumps(report, indent=2), encoding="utf-8"
        )
        raise ValueError("Each split needs audited positive AND explicit negative samples")
    manifest = {
        "schema_version": "1",
        "task": "person_objects",
        "labels": ["mobile_phone"],
        "samples": accepted,
        "audit": report,
        "audit_sha256": canonical_hash(report),
    }
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return report
