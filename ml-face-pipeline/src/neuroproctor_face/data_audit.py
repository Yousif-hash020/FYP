"""Preparation audit for approved local labeled data; never grants model acceptance."""

import hashlib
from pathlib import Path

import cv2
import numpy as np
from PIL import Image


def audit_samples(root, records):
    root = Path(root).resolve()
    if not records or len(records) > 10_000:
        raise ValueError("A bounded nonempty data manifest is required")
    seen_files, seen_pixels, subjects, sessions, near, issues = {}, {}, {}, {}, [], []
    admitted = []
    for record in records:
        identifier = record.get("id")
        if (
            record.get("rights_reviewed") is not True
            or record.get("labels_reviewed") is not True
            or record.get("label_origin") != "human_or_publisher_ground_truth"
            or not record.get("license")
            or not str(record.get("source_url", "")).startswith("https://")
        ):
            issues.append({"id": identifier, "reason": "RIGHTS_OR_GROUND_TRUTH_UNVERIFIED"})
            continue
        subject, session, split = (
            record.get("subject_id"),
            record.get("session_id"),
            record.get("split"),
        )
        if not subject or not session or split not in {"train", "validation", "test"}:
            issues.append({"id": identifier, "reason": "MISSING_GROUP_OR_SPLIT"})
            continue
        for value, groups in ((subject, subjects), (session, sessions)):
            if value in groups and groups[value] != split:
                issues.append({"id": identifier, "reason": "SUBJECT_OR_SESSION_SPLIT_LEAKAGE"})
            groups[value] = split
        relative = Path(record.get("relative_path", ""))
        if relative.is_absolute() or ".." in relative.parts or ":" in str(relative):
            raise ValueError("Only contained local data paths are accepted")
        path = root / relative
        if not path.resolve().is_relative_to(root) or path.is_symlink() or path.is_junction():
            raise ValueError("Data path escapes the owned data root")
        if not path.is_file() or path.stat().st_size > 8 * 1024 * 1024:
            issues.append({"id": identifier, "reason": "MISSING_OR_OVERSIZED_IMAGE"})
            continue
        data = path.read_bytes()
        sha = hashlib.sha256(data).hexdigest()
        if sha != record.get("sha256"):
            issues.append({"id": identifier, "reason": "HASH_MISMATCH"})
            continue
        try:
            with Image.open(path) as image:
                if image.width * image.height > 24_000_000:
                    raise ValueError("Image pixel bound exceeded")
                image.verify()
            with Image.open(path) as image:
                rgb = np.asarray(image.convert("RGB"))
        except (OSError, ValueError, Image.DecompressionBombError):
            issues.append({"id": identifier, "reason": "CORRUPT_OR_OVERSIZED_IMAGE"})
            continue
        pixel_sha = hashlib.sha256(rgb.tobytes()).hexdigest()
        if sha in seen_files or pixel_sha in seen_pixels:
            issues.append({"id": identifier, "reason": "EXACT_OR_PIXEL_DUPLICATE"})
        seen_files[sha] = identifier
        seen_pixels[pixel_sha] = identifier
        small = cv2.resize(cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY), (9, 8))
        bits = (small[:, 1:] > small[:, :-1]).ravel()
        for previous, previous_split, old_bits in near:
            if split != previous_split and np.count_nonzero(bits != old_bits) <= 3:
                issues.append(
                    {"id": identifier, "reason": "NEAR_DUPLICATE_ACROSS_SPLITS", "other": previous}
                )
        near.append((identifier, split, bits))
        boxes = record.get("face_boxes", [])
        if any(
            len(b) != 4
            or not np.isfinite(b).all()
            or min(b) < 0
            or max(b) > 1
            or b[2] <= b[0]
            or b[3] <= b[1]
            for b in boxes
        ):
            issues.append({"id": identifier, "reason": "INVALID_NORMALIZED_FACE_LABEL"})
            continue
        admitted.append(
            {
                "id": identifier,
                "sha256": sha,
                "pixel_sha256": pixel_sha,
                "width": rgb.shape[1],
                "height": rgb.shape[0],
                "split": split,
            }
        )
    return {
        "status": "BLOCKED" if issues else "PREPARATION_CHECKS_PASSED",
        "issues": issues,
        "inspected_images": len(admitted),
        "samples": admitted,
        "model_qualified": False,
        "legal_or_consent_certification": False,
    }
