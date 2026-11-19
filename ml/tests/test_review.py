import hashlib
import json

import pytest

from phone_training.data import CC_BY, audit_records, digest
from phone_training.review import apply_review


def test_quarantine_preserves_sources_and_cannot_rewrite_held_out_labels(tmp_path):
    samples = []
    for index in range(7):
        split = ("train", "validation", "test")[index // 2] if index < 6 else "train"
        key = str(index)
        positive = index % 2 == 0 and index != 6
        samples.append(
            {
                "id": key,
                "split": split,
                "author_id": key,
                "source_url": key,
                "sha256": hashlib.sha256(key.encode()).hexdigest(),
                "pixel_sha256": hashlib.sha256((key + "pixels").encode()).hexdigest(),
                "dhash": hashlib.sha256((key + "dhash").encode()).hexdigest()[:16],
                "license_url": CC_BY,
                "rights_evidence_sha256": "a" * 64,
                "presence": positive,
                "boxes": [[0, 0, 1, 1]] if positive else [],
                "label_basis": "publisher_human_boxes" if positive else "human_verified_absence",
            }
        )
    accepted, audit = audit_records(samples)
    assert len(accepted) == 7
    manifest = tmp_path / "original.json"
    manifest.write_text(json.dumps({"samples": samples, "audit": audit}))
    before = digest(manifest)
    review = tmp_path / "review.json"
    review.write_text(json.dumps({"decisions": [{"id": "6", "action": "quarantine"}]}))
    output = tmp_path / "reviewed.json"
    apply_review(manifest, review, output)
    result = json.loads(output.read_text())
    assert len(result["samples"]) == 6 and result["quarantine"][0]["sample"]["id"] == "6"
    assert digest(manifest) == before and result["parent_manifest_sha256"] == before
    review.write_text(json.dumps({"decisions": [{"id": "4", "action": "quarantine"}]}))
    with pytest.raises(ValueError, match="held-out"):
        apply_review(manifest, review, tmp_path / "illegal.json")
