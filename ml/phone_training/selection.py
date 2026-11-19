"""Offline candidate selection with explicit review gates and locked test identities."""

import hashlib

from phone_training.data import CC_BY, canonical_hash


def select_candidates(candidates, previous, *, targets, seed, max_per_author=2):
    """Plan acquisition only; no label approval follows from publisher metadata.

    Block every previous validation/test author and ID, not just exact image bytes.
    Decoded-pixel and perceptual comparisons still run after actual acquisition.
    """
    if not 1 <= max_per_author <= 4:
        raise ValueError("Invalid author cap")
    blocked_ids = {r["id"] for r in previous}
    blocked_authors = {r["author_id"] for r in previous if r["split"] != "train"}
    selected = []
    rejected = []
    counts = {split: {"positive": 0, "negative": 0} for split in targets}
    author_split = {}
    author_counts = {}
    ordered = sorted(
        candidates,
        key=lambda r: (
            not (not r["presence"] and r.get("hard_negative", False)),
            hashlib.sha256(f"{seed}/{r['id']}".encode()).hexdigest(),
        ),
    )
    seen = set()
    for row in ordered:
        key = row["id"]
        if key in seen:
            raise ValueError("Repeated candidate ID")
        seen.add(key)
        author = row.get("author_id")
        split = row["split"]
        label = "positive" if row["presence"] else "negative"
        reason = None
        if key in blocked_ids or author in blocked_authors:
            reason = "previous_data_or_held_out_author"
        elif split not in targets:
            reason = "test_or_unknown_split_not_for_acquisition"
        elif not author or not row.get("source_url"):
            reason = "missing_source_group"
        elif row.get("license_url") != CC_BY or not row.get("rights_evidence_sha256"):
            reason = "missing_license_record"
        elif author in author_split and author_split[author] != split:
            reason = "author_crosses_development_splits"
        elif author_counts.get(author, 0) >= max_per_author:
            reason = "author_cap"
        elif counts[split][label] >= targets[split][label]:
            reason = "stratum_quota"
        if reason:
            rejected.append({"id": key, "reason": reason})
            continue
        selected.append({**row, "review_status": "PENDING"})
        counts[split][label] += 1
        author_split[author] = split
        author_counts[author] = author_counts.get(author, 0) + 1
    return {
        "schema_version": "1",
        "selected": selected,
        "counts": counts,
        "rejected": rejected,
        "seed": seed,
        "targets": targets,
        "ready_for_training": False,
        "test_labels_accessed": False,
        "requirements": [
            "decode_and_integrity",
            "perceptual_duplicate_audit",
            "per_image_label_and_box_review",
            "source_license_review",
        ],
        "previous_identity_binding": canonical_hash(
            [{k: row[k] for k in ("id", "author_id", "split")} for row in previous]
        ),
    }


def require_reviewed(records, reviews):
    """Fail closed; a row's asserted review status alone cannot authorize training."""
    decisions = {r["id"]: r for r in reviews}
    if len(decisions) != len(reviews):
        raise ValueError("Repeated review decision")
    for row in records:
        decision = decisions.get(row["id"], {})
        if decision.get("decision") != "APPROVE" or not decision.get("reviewer"):
            raise ValueError("Every sample requires an explicit annotation review")
        expected = canonical_hash({k: row[k] for k in ("sha256", "presence", "boxes")})
        if decision.get("sample_label_binding") != expected:
            raise ValueError("Review no longer matches sample bytes and annotations")
        if decision.get("scope") != "TRAINING_DEVELOPMENT_ONLY":
            raise ValueError("Review is not independent acceptance evidence")
