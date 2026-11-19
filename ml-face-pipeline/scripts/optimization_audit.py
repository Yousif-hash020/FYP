"""Model-independent fresh-image overlap and immutable evidence audit."""

import hashlib

import cv2
from optimization_head import ROOT, read, save


def main():
    old, new, pixels, matches = {}, {}, {}, []
    for version in ["independent-v1", "independent-v2", "optimization-pass-01"]:
        for row in read(ROOT / "reports" / version / "wider-files.json"):
            blob_hash = row["sha256"]
            path = ROOT / ".local" / version / row.get("path", row.get("relative_path"))
            image = cv2.imread(str(path))
            assert image is not None
            pixel_hash = hashlib.sha256(str(image.shape).encode() + image.tobytes()).hexdigest()
            current = version == "optimization-pass-01"
            if current and (blob_hash in old or pixel_hash in pixels):
                matches.append(
                    {"new": row["id"], "prior": old.get(blob_hash, pixels.get(pixel_hash))}
                )
            (new if current else old)[blob_hash] = row["id"]
            if not current:
                pixels[pixel_hash] = row["id"]
    prior = read(ROOT / "reports/optimization-pass-01/prior-evidence-baseline.json")
    changed = [
        p
        for p, expected in prior.items()
        if hashlib.sha256((ROOT / p).read_bytes()).hexdigest() != expected
    ]
    save(
        "integrity-audit.json",
        {
            "prior_evidence_files": len(prior),
            "changed": changed,
            "fresh_WIDER_images": len(new),
            "prior_byte_or_pixel_matches": matches,
            "identity_overlap_not_measured": True,
        },
    )
    assert not changed and not matches
    print(
        {
            "prior_evidence_unchanged": len(prior),
            "new_images": len(new),
            "duplicate_matches": len(matches),
        },
        flush=True,
    )


if __name__ == "__main__":
    main()
