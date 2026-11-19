from pathlib import Path
from uuid import uuid4

import cv2
import numpy as np
import pytest
import torch

from neuroproctor_face import FacePipeline, SessionRef
from neuroproctor_face.compatibility import unavailable_observation
from neuroproctor_face.detection import DlibLandmarks, YuNetDetector
from neuroproctor_face.identity import FaceVerification, SFaceEmbedding
from neuroproctor_face.pad import MiniFASPad, pad_crop

ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture(scope="module")
def rgb():
    capture = cv2.VideoCapture(
        str(ROOT.parent / ".local_ai_staging/sania_surveillance/test_videos/headpose-detection.mp4")
    )
    capture.set(cv2.CAP_PROP_POS_FRAMES, 97)
    ok, bgr = capture.read()
    capture.release()
    assert ok
    return cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)


@pytest.mark.parametrize("device,compiled", [("cpu", False), ("cuda", False), ("cuda", True)])
def test_actual_pretrained_face_boxes_match_opencv(rgb, device, compiled):
    assert torch.cuda.is_available(), "GPU acceptance is not a CPU fallback result"
    torch.set_num_threads(2)
    detector = YuNetDetector(ROOT / ".local/yunet.onnx", device=device, compiled=compiled)
    reference = YuNetDetector(ROOT / ".local/yunet.onnx", device="opencv")
    actual, expected = detector.detect(rgb), reference.detect(rgb)
    assert len(actual) == len(expected) == 1
    assert np.max(np.abs(np.array(actual[0]["bbox"]) - expected[0]["bbox"])) < 0.01
    assert abs(actual[0]["confidence"] - expected[0]["confidence"]) < 1e-4
    detector.close()


@pytest.mark.parametrize(
    "device,size,compiled",
    [("cpu", 640, False), ("cuda", 640, False), ("cpu", 960, False), ("cuda", 960, True)],
)
def test_larger_input_preserves_original_coordinate_parity(rgb, device, size, compiled):
    detector = YuNetDetector(
        ROOT / ".local/yunet.onnx", device=device, input_size=size, compiled=compiled
    )
    reference = YuNetDetector(ROOT / ".local/yunet.onnx", device="opencv", input_size=size)
    actual, expected = detector.detect(rgb), reference.detect(rgb)
    assert len(actual) == len(expected) == 1
    assert np.max(np.abs(np.array(actual[0]["bbox"]) - expected[0]["bbox"])) < 0.01
    detector.close()


def test_actual_no_face_multiple_face_and_landmark_input(rgb):
    detector = YuNetDetector(ROOT / ".local/yunet.onnx")
    assert detector.detect(np.full((240, 320, 3), 127, np.uint8)) == []
    one = detector.detect(rgb)[0]
    x1, y1, x2, y2 = np.round(one["bbox"]).astype(int)
    crop = cv2.resize(rgb[max(0, y1 - 20) : y2 + 20, max(0, x1 - 20) : x2 + 20], (180, 220))
    two = np.full((260, 440, 3), 127, np.uint8)
    two[20:240, 20:200] = crop
    two[20:240, 240:420] = crop
    assert len(detector.detect(two)) == 2
    landmarks = DlibLandmarks(
        ROOT.parent
        / ".local_ai_staging/sania_surveillance/original_models"
        / "shape_predictor_68_face_landmarks.dat"
    )
    points = landmarks.detect(rgb, one["bbox"])
    assert points.shape == (68, 2) and np.isfinite(points).all()
    assert points[:, 0].min() >= 0 and points[:, 0].max() < rgb.shape[1]
    detector.close()


def test_wrong_local_models_fail_before_deserialization(tmp_path):
    wrong = tmp_path / "bad.onnx"
    wrong.write_bytes(b"untrusted")
    with pytest.raises(ValueError):
        YuNetDetector(wrong)
    with pytest.raises(ValueError):
        DlibLandmarks(wrong)
    with pytest.raises(ValueError):
        MiniFASPad(wrong)


def test_cuda_oom_recovers_on_cpu_without_stressing_hardware():
    class InjectedOOM(torch.nn.Module):
        def forward(self, value):
            raise torch.cuda.OutOfMemoryError("explicit unit fault injection")

    detector = YuNetDetector(ROOT / ".local/yunet.onnx")
    detector.model = InjectedOOM().cuda()
    assert detector.detect(np.zeros((240, 320, 3), np.uint8)) == []
    assert detector.device == "cpu" and detector.fallbacks == 1
    detector.close()


def test_cuda_startup_oom_recovers_without_compiling_on_gpu(monkeypatch):
    def fail_trace(*args, **kwargs):
        raise torch.cuda.OutOfMemoryError("explicit startup fault injection")

    monkeypatch.setattr(torch.jit, "trace", fail_trace)
    detector = YuNetDetector(ROOT / ".local/yunet.onnx", compiled=True)
    assert detector.device == "cpu" and detector.fallbacks == 1
    assert detector.detect(np.zeros((240, 320, 3), np.uint8)) == []
    detector.close()


@pytest.mark.parametrize("device", ["cpu", "cuda"])
def test_actual_pad_checkpoint_runs_without_classification_claim(rgb, device):
    detector = YuNetDetector(ROOT / ".local/yunet.onnx", device="opencv")
    box = detector.detect(rgb)[0]["bbox"]
    model = MiniFASPad(ROOT / ".local/minifas-v2.pth", device=device)
    result = model.diagnose(rgb, box)
    assert result["device"] == device and result["status"] == "UNQUALIFIED"
    assert result["decision"] is None and result["tested_attack_types"] == []
    assert 0 <= result["raw_non_bona_fide_score"] <= 1
    with pytest.raises(ValueError):
        pad_crop(rgb, [-5, 0, 20, 20])
    model.close()


def test_existing_backend_mapping_never_invents_pose_confidence(rgb):
    scope = SessionRef(uuid4(), uuid4(), uuid4())
    pipeline = FacePipeline(
        YuNetDetector(ROOT / ".local/yunet.onnx"), authorize=lambda k: k == scope
    )
    result = pipeline.process_frame(rgb, scope, 0)
    frame = unavailable_observation(
        result, rgb, segment_id=uuid4(), pts=0, timebase_num=1, timebase_den=1000
    )
    assert frame.pose is None and frame.status == "NOT_ANALYZED" and frame.uncertainty == 1
    assert not frame.persons and not frame.objects
    pipeline.close()


def test_actual_sface_artifact_and_unqualified_adapter(rgb):
    detector = YuNetDetector(ROOT / ".local/yunet.onnx", device="opencv")
    backend = SFaceEmbedding(ROOT / ".local/sface.onnx", detector)
    key = SessionRef(uuid4(), uuid4(), uuid4())
    verification = FaceVerification(backend, authorize=lambda scope: scope == key)
    result = verification.compare(key, rgb, lambda scope: rgb)
    assert result["status"] == "UNCERTAIN_UNQUALIFIED_MODEL"
    assert result["decision"] is None and result["threshold"] is None
    assert np.isfinite(result["similarity"]) and -1 <= result["similarity"] <= 1
