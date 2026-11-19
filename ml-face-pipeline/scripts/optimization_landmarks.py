"""Author-prescribed horizontal TTA, evaluated before accepting its runtime cost."""

import time

import cv2
import numpy as np
import torch
from evaluate import stats
from optimization_head import OUT, ROOT, V2, read, save

from neuroproctor_face.landmarks import FANLandmarks, fan_crop, fan_geometry, heatmap_points
from neuroproctor_face.scrfd import SCRFDDetector

PAIRS = [
    16,
    15,
    14,
    13,
    12,
    11,
    10,
    9,
    8,
    7,
    6,
    5,
    4,
    3,
    2,
    1,
    0,
    26,
    25,
    24,
    23,
    22,
    21,
    20,
    19,
    18,
    17,
    27,
    28,
    29,
    30,
    35,
    34,
    33,
    32,
    31,
    45,
    44,
    43,
    42,
    47,
    46,
    39,
    38,
    37,
    36,
    41,
    40,
    54,
    53,
    52,
    51,
    50,
    49,
    48,
    59,
    58,
    57,
    56,
    55,
    64,
    63,
    62,
    61,
    60,
    67,
    66,
    65,
]


def main():
    if (OUT / "landmark-flip-development.json").exists():
        raise ValueError("Preserve comparison")
    torch.set_num_threads(2)
    cv2.setNumThreads(2)
    torch.cuda.set_per_process_memory_fraction(0.45)
    rows = [
        r
        for r in read(ROOT / "reports/independent-v2/mpiiface-selection.json")["records"]
        if r["split"] == "development"
    ]
    files = {r["id"]: r for r in read(ROOT / "reports/independent-v2/mpiiface-files.json")}
    detector = SCRFDDetector(V2 / "scrfd-10g.onnx", threshold=0.3)
    fan = FANLandmarks(V2 / "2dfan.pth")
    result = []
    timing = []
    for row in rows:
        rgb = cv2.cvtColor(cv2.imread(str(V2 / files[row["id"]]["path"])), cv2.COLOR_BGR2RGB)
        faces = detector.detect(rgb)
        before = after = None
        if len(faces) == 1:
            center, scale = fan_geometry(faces[0]["bbox"])
            crop = fan_crop(rgb, center, scale)
            x = torch.from_numpy(crop.transpose(2, 0, 1).copy()).float()[None] / 255
            tick = time.perf_counter()
            a = fan.forward(x)[-1]
            first = (time.perf_counter() - tick) * 1000
            tick = time.perf_counter()
            b = fan.forward(x.flip(-1))[-1][:, PAIRS].flip(-1)
            second = (time.perf_counter() - tick) * 1000
            before = heatmap_points(a[0].cpu().numpy(), center, scale)
            after = heatmap_points(((a + b) / 2)[0].cpu().numpy(), center, scale)
            timing.append([first, first + second])
        gt = np.array(row["human_reviewed_six_landmarks_xy"]).reshape(6, 2)
        norm = np.linalg.norm(gt[:2].mean(axis=0) - gt[2:4].mean(axis=0))
        result.append(
            {
                "id": row["id"],
                "baseline_nme": None
                if before is None
                else float(
                    np.linalg.norm(before[[36, 39, 42, 45, 48, 54]] - gt, axis=1).mean() / norm
                ),
                "flip_nme": None
                if after is None
                else float(
                    np.linalg.norm(after[[36, 39, 42, 45, 48, 54]] - gt, axis=1).mean() / norm
                ),
            }
        )
    summary = {
        k: float(np.mean([r[k] for r in result if r[k] is not None]))
        for k in ["baseline_nme", "flip_nme"]
    }
    save(
        "landmark-flip-development.json",
        {
            "summary": summary,
            "records": result,
            "latency_baseline": stats([v[0] for v in timing]),
            "latency_flip": stats([v[1] for v in timing]),
            "fresh_full68_qualification": False,
            "full68_blocker": (
                "COFW507 already opened; new native68 GT required; "
                "300W publisher requires personal-data form"
            ),
        },
    )
    print(summary, flush=True)
    detector.close()
    fan.close()


if __name__ == "__main__":
    main()
