"""Actual pinned model execution, independent graph oracle and CUDA cleanup."""

import json
from pathlib import Path
from uuid import uuid4

import cv2
import numpy as np
import pytest
import torch

from neuroproctor_face import FacePipeline, SessionRef
from neuroproctor_face.geometry import PoseConfig
from neuroproctor_face.landmarks import FANLandmarks
from neuroproctor_face.learned import LearnedGaze, LearnedHeadPose
from neuroproctor_face.scrfd import SCRFDDetector

ROOT = Path(__file__).resolve().parents[2]
LOCAL = ROOT / ".local/independent-v2"


@pytest.fixture(scope="module")
def public_rgb():
    plan = json.loads((ROOT / "reports/independent-v2/pointing-selection.json").read_text())
    row = next(
        r for r in plan["records"] if r["split"] == "development" and r["pan"] == r["tilt"] == 0
    )
    return cv2.cvtColor(cv2.imread(str(LOCAL / row["path"])), cv2.COLOR_BGR2RGB)


@pytest.mark.parametrize("device,size", [("cpu", 640), ("cuda", 640), ("cpu", 960), ("cuda", 960)])
def test_scrfd_actual_graph_matches_independent_oracle(device, size):
    import onnxruntime as ort

    torch.set_num_threads(2)
    cv2.setNumThreads(2)
    model = SCRFDDetector(LOCAL / "scrfd-10g.onnx", device=device, input_size=size)
    image = np.random.default_rng(19).integers(0, 256, (size, size, 3), np.uint8)
    options = ort.SessionOptions()
    options.intra_op_num_threads = 2
    options.log_severity_level = 3
    ref = ort.InferenceSession(
        str(LOCAL / "scrfd-10g.onnx"), options, providers=["CPUExecutionProvider"]
    )
    expected = ref.run(
        None, {"input.1": ((image.transpose(2, 0, 1).astype(np.float32) - 127.5) / 128)[None]}
    )
    actual = model._outputs(image)
    assert max(np.max(np.abs(a - b)) for a, b in zip(actual, expected, strict=True)) < 2e-4
    assert model.device == device
    model.close()
    model.close()


def test_scrfd_oom_fallback_and_invalid_frames():
    class OOM(torch.nn.Module):
        def forward(self, x):
            raise torch.cuda.OutOfMemoryError("test injection")

    model = SCRFDDetector(LOCAL / "scrfd-10g.onnx", compiled=False)
    model.model = OOM().cuda()
    assert model.detect(np.zeros((240, 320, 3), np.uint8)) == []
    assert model.device == "cpu" and model.fallbacks == 1
    with pytest.raises(ValueError):
        model.detect(np.zeros((240, 320, 3), float))
    model.close()


def test_actual_learned_pipeline_calibration_scope_and_cleanup(public_rgb):
    torch.set_num_threads(2)
    # Initialize cuBLAS's process-lifetime workspace before measuring model
    # cleanup. It is not an instance weight/crop retained by this package.
    with torch.inference_mode():
        warm = torch.zeros((1, 2048), device="cuda") @ torch.ones((2048, 90), device="cuda")
    del warm
    start = torch.cuda.memory_allocated()
    choice = json.loads((ROOT / "reports/independent-v2/head-choice.json").read_text())
    scope = SessionRef(uuid4(), uuid4(), uuid4())
    other = SessionRef(uuid4(), uuid4(), uuid4())
    pipeline = FacePipeline(
        SCRFDDetector(LOCAL / "scrfd-10g.onnx", threshold=0.3),
        FANLandmarks(LOCAL / "2dfan.pth"),
        authorize=lambda k: k in {scope, other},
        head_estimator=LearnedHeadPose(
            LOCAL / "6drepnet-hf.pth", margin=choice["margin"], axis_signs=choice["axis_signs"]
        ),
        gaze_estimator=LearnedGaze(LOCAL / "l2cs-gaze360.pth", axis_signs=(-1, -1)),
        pose_config=PoseConfig(**choice["thresholds"]),
    )
    pipeline.request_calibration(scope)
    for index in range(5):
        result = pipeline.process_frame(public_rgb, scope, index * 100)
    assert result["head_pose"]["direction"] == "FORWARD"
    assert result["head_pose"]["confidence"] is None
    assert result["models"]["landmarks"]["device"] == "cuda"
    assert pipeline.process_frame(public_rgb, other, 0)["head_pose"]["direction"] == "UNKNOWN"
    assert result["production_accepted"] is False
    pipeline.close()
    assert not pipeline.sessions and pipeline.head_estimator is None
    assert torch.cuda.memory_allocated() <= start + 2 * 1024**2
