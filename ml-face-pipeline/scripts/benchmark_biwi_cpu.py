"""Small real CPU fallback/runtime check on development images only."""

import time

import cv2
import torch
from evaluate import Monitor, stats
from optimization3 import LOCAL, V2, read, save, sha

from neuroproctor_face.learned import LearnedHeadPose
from neuroproctor_face.scrfd import SCRFDDetector


def main():
    from optimization3 import OUT

    rows = [r for r in read(OUT / "biwi-selection.json")["records"] if r["split"] == "development"][
        :5
    ]
    files = {r["id"]: r for r in read(OUT / "biwi-development-files.json")}
    torch.set_num_threads(2)
    cv2.setNumThreads(2)
    monitor = Monitor()
    detector = SCRFDDetector(V2 / "scrfd-10g.onnx", input_size=640, threshold=0.3, device="cpu")
    model = LearnedHeadPose(
        V2 / "6drepnet-hf.pth", margin=0.15, axis_signs=(-1, 1, 1), device="cpu"
    )
    times, outputs = [], []
    try:
        for row in rows:
            path = LOCAL / files[row["pose"]]["path"]
            assert sha(path) == files[row["pose"]]["sha256"]
            rgb = cv2.cvtColor(cv2.imread(str(path)), cv2.COLOR_BGR2RGB)
            tick = time.perf_counter()
            faces = detector.detect(rgb)
            angles = model.estimate(rgb, faces[0]["bbox"]) if len(faces) == 1 else None
            times.append((time.perf_counter() - tick) * 1000)
            outputs.append(
                {"id": row["pose"], "face_count": len(faces), "finite_angles": angles is not None}
            )
        save(
            "head-biwi-CPU-runtime.json",
            {
                "samples": len(rows),
                "split": "development",
                "latency_detector_plus_head": stats(times),
                "devices": {"detector": detector.device, "head": model.device},
                "resources": monitor.close(),
                "outputs": outputs,
                "accuracy_not_reestimated": True,
                "limitations": (
                    "Five image functional/runtime sample including cold first call; "
                    "not a multicamera capacity claim"
                ),
            },
        )
        print({"CPU_FPS": stats(times)["fps_inverse_mean"], "samples": len(rows)}, flush=True)
    finally:
        detector.close()
        model.close()
        if monitor.thread.is_alive():
            monitor.close()


if __name__ == "__main__":
    main()
