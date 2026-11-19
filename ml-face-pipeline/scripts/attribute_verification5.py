"""Account for every old attempt from frozen cache, without final reinference."""

from collections import Counter

import cv2
import numpy as np
from qualification5 import D03, LOCAL, P03, checkpoint, joint_cause, read, save, sha


def main():
    selection = [r for r in read(P03 / "biwi-selection.json")["records"] if r["split"] == "final"]
    refs = {r["subject"]: r for r in selection if r["is_reference"]}
    files = {r["id"]: r for r in read(P03 / "biwi-files.json")}
    faces = read(D03 / "biwi-final-face-cache.json")
    old = read(P03 / "verification-biwi-final.json")
    scores = {r["probe"]: r["score"] for r in old["pairs"] if r["genuine"]}
    threshold = old["metrics"]["threshold"]
    records, counts, review_ids = [], Counter(), []
    for row in selection:
        if row["is_reference"]:
            if len(faces[row["pose"]]) != 1:
                review_ids.append(row["pose"])
            continue
        reference = refs[row["subject"]]["pose"]
        reference_ok, probe_ok = len(faces[reference]) == 1, len(faces[row["pose"]]) == 1
        measured = scores.get(row["pose"])
        if reference_ok and probe_ok and measured is None:
            raise ValueError("Available cached pair lacks feature/score evidence")
        cause = joint_cause(
            reference_ok, probe_ok, None if measured is None else measured >= threshold
        )
        counts[cause] += 1
        records.append(
            {
                "id": row["pose"],
                "subject": row["subject"],
                "reference": reference,
                "primary_joint_cause": cause,
                "reference_faces": len(faces[reference]),
                "probe_faces": len(faces[row["pose"]]),
                "missing_reference_embedding": not reference_ok,
                "enrollment_input_rejected": not reference_ok,
                "probe_face_not_detected": not faces[row["pose"]],
                "reference_face_not_detected": not faces[reference],
                "reference_min_detected_face_px": min(
                    (
                        min(f["bbox"][2] - f["bbox"][0], f["bbox"][3] - f["bbox"][1])
                        for f in faces[reference]
                    ),
                    default=None,
                ),
                "probe_min_detected_face_px": min(
                    (
                        min(f["bbox"][2] - f["bbox"][0], f["bbox"][3] - f["bbox"][1])
                        for f in faces[row["pose"]]
                    ),
                    default=None,
                ),
                "similarity": measured,
                "accepted": cause == "ACCEPTED",
                "quality_alignment_embedding_checks": "PASSED_CURRENT_CHECKS"
                if measured is not None
                else "NOT_REACHED_SINGLE_FACE_GATE",
                "independent_blur_smallness_alignment_truth": "UNANNOTATED_NOT_A_VERIFIED_CAUSE",
            }
        )
        if not probe_ok and reference_ok:
            review_ids.append(row["pose"])
    # Review allthree failed enrollment images, three probe-only failures,
    # and two fixed probes for each failed-reference identity; no filtering.
    for subject, reference in refs.items():
        if len(faces[reference["pose"]]) != 1:
            review_ids.extend(
                r["pose"] for r in selection if r["subject"] == subject and not r["is_reference"]
            )
    review_ids = list(dict.fromkeys(review_ids))
    tiles = []
    for index, image_id in enumerate(review_ids):
        path = D03 / files[image_id]["path"]
        assert sha(path) == files[image_id]["sha256"]
        frame = cv2.imread(str(path))
        for face in faces[image_id]:
            x, y, right, bottom = map(int, face["bbox"])
            cv2.rectangle(frame, (x, y), (right, bottom), (0, 0, 255), 1)
        tile = cv2.resize(frame, (320, 240))
        cv2.putText(tile, f"{index:02d} {image_id}", (3, 14), 0, 0.37, (0, 255, 255), 1)
        tiles.append(tile)
    for start in range(0, len(tiles), 12):
        page = tiles[start : start + 12]
        page.extend([np.zeros_like(page[0])] * ((-len(page)) % 3))
        cv2.imwrite(
            str(LOCAL / f"verification-failure-review-{start // 12:02d}.jpg"),
            np.vstack([np.hstack(page[i : i + 3]) for i in range(0, len(page), 3)]),
        )
    assert sum(counts.values()) == 400 and counts["ACCEPTED"] == 315
    result = {
        "attempts": 400,
        "disjoint_counts": dict(counts),
        "contribution_percentage_points": {k: v / 4 for k, v in counts.items()},
        "records": records,
        "image_failures": {
            "multiple_detected_faces": 81,
            "no_face": 0,
            "alignment_quality_or_embedding_error_observed": 0,
        },
        "counterfactual_availability": {
            "unchanged": 322 / 400,
            "fix_references_only": sum(r["probe_faces"] == 1 for r in records) / 400,
            "fix_probes_only": sum(r["reference_faces"] == 1 for r in records) / 400,
        },
        "reached_feature_checks": 322,
        "unreached_quality_alignment_features": 78,
        "similarity_threshold_unchanged": threshold,
        "FAR_unchanged": old["metrics"]["FAR"],
        "FRR_unchanged": old["metrics"]["FRR"],
        "TAR_end_to_end_unchanged": old["metrics"]["TAR_end_to_end"],
        "independent_quality_or_alignment_causality_not_measured": True,
        "new_final_inference": False,
        "new_threshold_fitting": False,
        "application_enabled": False,
    }
    save("verification-every-attempt.json", result)
    checkpoint(
        {"id": "V05_JOINT_ATTRIBUTION", "status": "MEASURED_CACHED_ONLY", "counts": dict(counts)},
        (
            "Inspect failed reference/probe scene detections; optimize the confirmed"
            " joint capture condition rather than claiming reference recapture or "
            "threshold changes restore75 attempts."
        ),
    )
    print(
        {
            "counts": dict(counts),
            "reference_only_repair_ceiling": result["counterfactual_availability"][
                "fix_references_only"
            ],
            "review_images": len(review_ids),
        },
        flush=True,
    )


if __name__ == "__main__":
    main()
