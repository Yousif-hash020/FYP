"""Independent graph oracle for the two larger research-only static shapes."""

import sys
from pathlib import Path

import numpy as np
import pytest
import torch

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
from evaluate_resolution_resume import ResolutionSCRFD  # noqa: E402
from optimization3 import V2  # noqa: E402


@pytest.mark.parametrize("size", [1280, 1536])
def test_larger_cuda_graph_matches_independent_cpu_onnx(size):
    import onnxruntime as ort

    if not torch.cuda.is_available() or torch.cuda.mem_get_info()[0] < 1800 * 1024**2:
        pytest.skip("Available CUDA memory required for bounded research profile")
    torch.set_num_threads(2)
    torch.cuda.set_per_process_memory_fraction(0.45)
    model = ResolutionSCRFD(size)
    try:
        image = np.random.default_rng(19).integers(0, 256, (size, size, 3), np.uint8)
        options = ort.SessionOptions()
        options.intra_op_num_threads = 2
        options.log_severity_level = 3
        reference = ort.InferenceSession(
            str(V2 / "scrfd-10g.onnx"), options, providers=["CPUExecutionProvider"]
        )
        expected = reference.run(
            None, {"input.1": ((image.transpose(2, 0, 1).astype(np.float32) - 127.5) / 128)[None]}
        )
        actual = model._outputs(image)
        assert max(np.max(np.abs(a - b)) for a, b in zip(actual, expected, strict=True)) < 2e-4
    finally:
        model.close()
