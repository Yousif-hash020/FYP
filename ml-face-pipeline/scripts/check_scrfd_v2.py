"""Independent ONNX Runtime oracle for native CPU/CUDA and serialized profiles."""

import zlib

import cv2
import numpy as np
import torch
from study_v2 import DATA1, LOCAL, save, sha

from neuroproctor_face.benchmark_data import RemoteZip, Transfer
from neuroproctor_face.scrfd import SCRFDDetector


def main():
    import onnxruntime as ort

    torch.set_num_threads(2)
    cv2.setNumThreads(2)
    transfer = Transfer(1024**2, 60, cache_directory=LOCAL / "model-cache")
    official = RemoteZip(
        transfer,
        "https://github.com/deepinsight/insightface/releases/download/v0.7/buffalo_l.zip",
        288621354,
    ).entries["det_10g.onnx"]
    path = LOCAL / "scrfd-10g.onnx"
    assert path.stat().st_size == official.file_size
    assert zlib.crc32(path.read_bytes()) & 0xFFFFFFFF == official.CRC
    options = ort.SessionOptions()
    options.intra_op_num_threads = 2
    oracle = ort.InferenceSession(str(path), options, providers=["CPUExecutionProvider"])
    results = []
    image = cv2.cvtColor(
        cv2.imread(str(next((DATA1 / "pointing04").glob("*+0+0.jpg")))), cv2.COLOR_BGR2RGB
    )
    for size in [640, 960]:
        h, w = image.shape[:2]
        s = min(size / h, size / w)
        real = np.zeros((size, size, 3), np.uint8)
        real[: round(h * s), : round(w * s)] = cv2.resize(image, (round(w * s), round(h * s)))
        inputs = {
            "public_neutral": real,
            "seeded_pixels": np.random.default_rng(20261031).integers(
                0, 256, (size, size, 3), dtype=np.uint8
            ),
        }
        for device in ["cpu", "cuda"]:
            model = SCRFDDetector(path, input_size=size, device=device)
            for name, rgb in inputs.items():
                x = ((rgb.transpose(2, 0, 1).astype(np.float32) - 127.5) / 128)[None]
                target = oracle.run(None, {"input.1": x})
                observed = model._outputs(rgb)
                errors = [
                    float(np.max(np.abs(a - b))) for a, b in zip(target, observed, strict=True)
                ]
                assert max(errors) < 2e-4, errors
                results.append(
                    {"size": size, "device": device, "input": name, "max_abs_errors": errors}
                )
            if device == "cuda":
                export = LOCAL / f"scrfd-10g-cuda-{size}.pt"
                model.model.save(str(export))
                reloaded = torch.jit.load(str(export), map_location="cuda").eval()
                with torch.inference_mode():
                    tensor = torch.from_numpy(x).cuda()
                    delta = max(
                        float(torch.max(torch.abs(a - b)))
                        for a, b in zip(model.model(tensor), reloaded(tensor), strict=True)
                    )
                assert delta == 0
                results.append(
                    {
                        "export": export.name,
                        "sha256": sha(export),
                        "reload_max_error": delta,
                        "fixed_input_shape": [1, 3, size, size],
                    }
                )
                del reloaded, tensor
            model.close()
    save(
        "scrfd-parity.json",
        {
            "oracle": "onnxruntime1.23.2 CPU exact ONNX graph",
            "results": results,
            "official_zip_size_crc_verified": True,
            "model_sha256": sha(path),
            "download": (
                "pinned immich-app/buffalo_l HF mirror; GitHub member transfer rate-limited"
            ),
            "restriction": "InsightFace weights noncommercial research; no redistribution here",
            "opencv_dnn_rejected": (
                "Observed score differences up to .22 on a functional fixture; "
                "native CPU/CUDA instead agree with ORT"
            ),
        },
    )


if __name__ == "__main__":
    main()
