"""Explain opened v1 failures without rerunning or choosing parameters on them."""

from collections import defaultdict

import cv2
import numpy as np
from study_v2 import DATA1, LOCAL, V1, assert_v1, load, save

from neuroproctor_face.accuracy import box_iou, detection_metrics


def main():
    assert_v1()
    records = [r for r in load("wider-selection.json", V1)["records"] if r["split"] == "holdout"]
    blocked = set(load("wider-admission.json", V1)["blocked_ids"])
    records = [r for r in records if r["id"] not in blocked]
    files = {r["id"]: r for r in load("wider-files.json", V1)}
    predictions = load("wider-holdout-960-predictions.json", DATA1)
    strata = defaultdict(lambda: {"faces": 0, "hits": 0})
    truth, samples = {}, []
    caps, empty, tiny = [], [], 0
    for row in records:
        key, valid, ignored = row["id"], [], []
        annotations = []
        for b in row["boxes_xywh_attributes"]:
            x, y, w, h = b[:4]
            if min(w, h) <= 0:
                continue
            (ignored if b[7] else valid).append([x, y, x + w, y + h])
            if not b[7]:
                annotations.append(b)
        truth[key] = {"valid": valid, "ignore": ignored}
        hits = set()
        for pred in predictions[key]:
            if pred["confidence"] < 0.5:
                continue
            overlap = box_iou(pred["bbox"], valid)
            eligible = [i for i, x in enumerate(overlap) if x >= 0.5 and i not in hits]
            if eligible:
                hits.add(max(eligible, key=lambda i: overlap[i]))
        if len(valid) > 32:
            caps.append({"image": key, "faces": len(valid), "cap_forced_misses": len(valid) - 32})
        if not predictions[key]:
            empty.append(key)
        for i, b in enumerate(annotations):
            tiny += min(b[2:4]) < 4
            groups = [
                "size_"
                + ("under32" if min(b[2:4]) < 32 else "32to95" if min(b[2:4]) < 96 else "96plus"),
                f"blur_{b[4]}",
                f"illumination_{b[6]}",
                f"occlusion_{b[8]}",
                f"pose_{b[9]}",
                "crowd_"
                + ("over32" if len(valid) > 32 else "2to32" if len(valid) > 1 else "single"),
            ]
            for group in groups:
                strata[group]["faces"] += 1
                strata[group]["hits"] += i in hits
        samples.append((len(valid) - len(hits), key, valid, hits))
    metric = detection_metrics(truth, {k: predictions[k] for k in truth}, threshold=0.5)
    published = load("wider-holdout.json", V1)["models"]["960"]["thresholds"]["0.5"]["all_faces"]
    assert all(
        metric[k] == published[k]
        for k in ["true_positives", "false_positives", "false_negatives", "f1"]
    )
    for value in strata.values():
        value["recall"] = value["hits"] / value["faces"]
    # Deterministic visual audit of largest miss groups, no configuration selection.
    panels = []
    for misses, key, valid, hits in sorted(samples, reverse=True)[:8]:
        image = cv2.imread(str(DATA1 / files[key]["relative_path"]))
        for i, box in enumerate(valid):
            x1, y1, x2, y2 = map(round, box)
            cv2.rectangle(image, (x1, y1), (x2, y2), (0, 200, 0) if i in hits else (0, 0, 255), 2)
        for p in predictions[key]:
            if p["confidence"] >= 0.5:
                x1, y1, x2, y2 = map(round, p["bbox"])
                cv2.rectangle(image, (x1, y1), (x2, y2), (255, 180, 0), 1)
        h, w = image.shape[:2]
        panel = np.zeros((360, 480, 3), np.uint8)
        scale = min(480 / w, 330 / h)
        resized = cv2.resize(image, (round(w * scale), round(h * scale)))
        panel[: resized.shape[0], : resized.shape[1]] = resized
        cv2.putText(
            panel,
            f"GT {len(valid)} / missed {misses}",
            (5, 350),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.5,
            (255, 255, 255),
            1,
        )
        panels.append(panel)
    cv2.imwrite(
        str(LOCAL / "v1-failure-examples.jpg"),
        np.vstack([np.hstack(panels[:4]), np.hstack(panels[4:])]),
    )
    save(
        "v1-face-audit.json",
        {
            "v1_reproduced_from_cached_predictions": True,
            "tuning_on_v1_holdout": False,
            "strata": dict(strata),
            "crowds_exceeding_32": caps,
            "cap_minimum_forced_misses": sum(r["cap_forced_misses"] for r in caps),
            "no_raw_predictions": empty,
            "valid_faces_under4px": tiny,
            "annotated_faces": metric["annotated_faces"],
            "counts": {
                k: metric[k] for k in ["true_positives", "false_positives", "false_negatives", "f1"]
            },
            "label_mapping": (
                "WIDER x,y,w,h,blur,expression,illumination,invalid,occlusion,pose; invalid index7"
            ),
            "coordinate_check": (
                "xywh converted to half-open xyxy; actual CPU/CUDA/OpenCV "
                "parity covered by original tests"
            ),
            "visuals": ".local/independent-v2/v1-failure-examples.jpg",
            "unmeasured_attributes": [
                "independent motion versus defocus blur",
                "subject identity",
                "webcam domain",
            ],
        },
    )


if __name__ == "__main__":
    main()
