from uuid import uuid4

import numpy as np
import pytest

from neuroproctor_face import SessionRef
from neuroproctor_face.identity import FaceVerification, SFaceEmbedding


class Embeddings:
    def embedding(self, rgb):
        return np.ones(16) if rgb.mean() > 100 else -np.ones(16)


def test_reference_is_never_read_without_current_scope_or_configured_model():
    key = SessionRef(uuid4(), uuid4(), uuid4())

    def forbidden(scope):
        raise AssertionError("Reference read must not occur")

    with pytest.raises(PermissionError):
        FaceVerification().compare(key, None, forbidden)
    result = FaceVerification(authorize=lambda s: True).compare(key, None, forbidden)
    assert result["status"] == "MODEL_NOT_CONFIGURED"


@pytest.mark.parametrize("value,score", [(200, 1.0), (20, -1.0)])
def test_diagnostic_comparison_never_becomes_a_match_verdict(value, score):
    key = SessionRef(uuid4(), uuid4(), uuid4())
    reference = np.full((64, 64, 3), 200, np.uint8)
    verifier = FaceVerification(Embeddings(), authorize=lambda s: s == key)
    result = verifier.compare(key, np.full((64, 64, 3), value, np.uint8), lambda s: reference)
    assert result["similarity"] == score and result["decision"] is None
    assert result["status"] == "UNCERTAIN_UNQUALIFIED_MODEL"
    assert (reference == 200).all()


def test_reference_revocation_during_processing_rejects_score():
    calls = []

    def authority(scope):
        calls.append(scope)
        return len(calls) == 1

    image = np.full((64, 64, 3), 200, np.uint8)
    with pytest.raises(PermissionError):
        FaceVerification(Embeddings(), authorize=authority).compare(
            SessionRef(uuid4(), uuid4(), uuid4()), image, lambda s: image
        )


def test_unavailable_embedding_artifact_rejected_before_opencv_loading(tmp_path):
    with pytest.raises(ValueError):
        SFaceEmbedding(tmp_path / "missing.onnx", None)
