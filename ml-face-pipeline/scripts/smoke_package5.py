"""Isolated installed-wheel smoke; cached development input, no accuracy claim."""

import json
import sys
from pathlib import Path
from uuid import uuid4

ROOT = Path(__file__).resolve().parents[1]
TARGET = ROOT / ".local/installed-package-0.3.1-final"
sys.path.insert(0, str(ROOT / ".local/deps"))
sys.path.insert(0, str(TARGET))

import cv2  # noqa: E402
import numpy as np  # noqa: E402
import torch  # noqa: E402

import neuroproctor_face  # noqa: E402
from neuroproctor_face import FacePipeline, SessionRef  # noqa: E402
from neuroproctor_face.identity import SFaceEmbedding  # noqa: E402
from neuroproctor_face.learned import LearnedHeadPose  # noqa: E402
from neuroproctor_face.scrfd import SCRFDDetector  # noqa: E402


def main():
    assert Path(neuroproctor_face.__file__).resolve().is_relative_to(TARGET.resolve())
    torch.set_num_threads(2)
    cv2.setNumThreads(2)
    torch.cuda.set_per_process_memory_fraction(0.45)
    records = json.loads(
        (ROOT / "reports/independent-v2/pointing-selection.json").read_text(encoding="utf-8")
    )["records"]
    row = next(r for r in records if r["split"] == "development" and r["pan"] == r["tilt"] == 0)
    local = ROOT / ".local/independent-v2"
    image = cv2.cvtColor(cv2.imread(str(local / row["path"])), cv2.COLOR_BGR2RGB)
    results = {}
    for device in ("cpu", "cuda"):
        detector = SCRFDDetector(local / "scrfd-10g.onnx", device=device, threshold=0.3)
        head = LearnedHeadPose(
            local / "6drepnet-hf.pth", device=device, margin=0.15, axis_signs=(-1, 1, 1)
        )
        assert detector.device == head.device == device
        faces = detector.detect(image)
        assert len(faces) == 1
        angles = head.estimate(image, faces[0]["bbox"])
        assert angles is not None and np.isfinite(angles).all()
        feature = SFaceEmbedding(ROOT / ".local/sface.onnx", detector).embedding(image)
        assert feature.size == 128 and np.isfinite(feature).all()
        feature.fill(0)
        key = SessionRef(uuid4(), uuid4(), uuid4())
        pipeline = FacePipeline(
            detector,
            authorize=lambda scope, authorized=key: scope == authorized,
            emit_temporal=True,
            enable_head=False,
            enable_eyes=False,
        )
        blank = np.zeros_like(image)
        for timestamp in (0, 500, 1000):
            result = pipeline.process_frame(blank, key, timestamp)
        assert result["observations"][0]["phase"] == "START"
        end = pipeline.process_frame(blank, key, 2001)["observations"]
        assert len(end) == 1 and end[0]["phase"] == "END" and end[0]["end_ms"] == 1000
        results[device] = {
            "faces": 1,
            "finite_head_angles": True,
            "SFace_transient_feature_size": 128,
            "confirmed_pipeline_gap_closes": True,
            "actual_detector_device": detector.device,
            "actual_head_device": head.device,
        }
        pipeline.close()
        head.close()
    output = ROOT / "reports/optimization-pass-05/installed-final-smoke.json"
    if output.exists():
        raise ValueError("Preserve existing installed smoke evidence")
    output.write_text(json.dumps(results, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(results))


if __name__ == "__main__":
    main()
