"""Real-input CUDA reload and CPU portability checks for optional neural models."""

import cv2
import torch
from PIL import Image
from study_v2 import LOCAL, REPORT, load, save, sha

from neuroproctor_face.landmarks import FANLandmarks, fan_crop, fan_geometry
from neuroproctor_face.learned import LearnedGaze, LearnedHeadPose, face_crop
from neuroproctor_face.scrfd import SCRFDDetector


def tensors(value):
    return [value] if isinstance(value, torch.Tensor) else list(value)


def main():
    if (REPORT / "neural-exports.json").exists():
        raise ValueError("Preserve export evidence")
    torch.set_num_threads(2)
    cv2.setNumThreads(2)
    torch.cuda.set_per_process_memory_fraction(0.5)
    row = next(
        r
        for r in load("pointing-selection.json")["records"]
        if r["split"] == "development" and r["pan"] == r["tilt"] == 0
    )
    rgb = cv2.cvtColor(cv2.imread(str(LOCAL / row["path"])), cv2.COLOR_BGR2RGB)
    detector = SCRFDDetector(LOCAL / "scrfd-10g.onnx")
    box = detector.detect(rgb)[0]["bbox"]
    detector.close()
    artifacts = []
    for name, cls, weight in [
        ("fan-native68", FANLandmarks, "2dfan.pth"),
        ("6drepnet", LearnedHeadPose, "6drepnet-hf.pth"),
        ("l2cs", LearnedGaze, "l2cs-gaze360.pth"),
    ]:
        model = cls(LOCAL / weight)
        if name == "fan-native68":
            center, scale = fan_geometry(box)
            crop = fan_crop(rgb, center, scale)
            real = torch.from_numpy(crop.transpose(2, 0, 1).copy()).float()[None] / 255
        elif name == "6drepnet":
            real = model.transform(Image.fromarray(face_crop(rgb, box, model.margin)))[None]
        else:
            real = model.transform(cv2.resize(face_crop(rgb, box), (224, 224)))[None]
        real = real.cuda()
        torch.manual_seed(20261031)
        inputs = {"public_development_crop": real, "seeded_tensor": torch.rand_like(real)}
        with torch.inference_mode():
            compiled = torch.jit.trace(model.model, real, strict=False).eval()
            path = LOCAL / (name + "-cuda-fp32.pt")
            compiled.save(str(path))
            restored = torch.jit.load(str(path), map_location="cuda").eval()
            portable = torch.jit.load(str(path), map_location="cpu").eval()
            measurements = []
            for tag, x in inputs.items():
                expected = tensors(model.model(x))
                actual = tensors(restored(x))
                cpu = tensors(portable(x.cpu()))
                gpu_error = max(
                    float(torch.max(torch.abs(a - b)))
                    for a, b in zip(expected, actual, strict=True)
                )
                cpu_error = max(
                    float(torch.max(torch.abs(a.cpu() - b)))
                    for a, b in zip(expected, cpu, strict=True)
                )
                assert gpu_error < 2e-4 and cpu_error < 2e-4, (name, gpu_error, cpu_error)
                measurements.append(
                    {
                        "input": tag,
                        "cuda_reload_max_abs": gpu_error,
                        "cpu_portability_max_abs": cpu_error,
                    }
                )
                del expected, actual, cpu
        artifacts.append(
            {
                "id": name + "-export",
                "path": path.relative_to(LOCAL.parent.parent).as_posix(),
                "bytes": path.stat().st_size,
                "sha256": sha(path),
                "source_checkpoint_sha256": sha(LOCAL / weight),
                "input_shape": list(real.shape),
                "input_color": (
                    "RGB; normalized float32 as publisher; "
                    "preprocessing/crop outside exported graph"
                ),
                "accuracy_qualification_inferred": False,
                "measurements": measurements,
            }
        )
        del compiled, restored, portable, inputs, real
        model.close()
    save(
        "neural-exports.json",
        {
            "artifacts": artifacts,
            "device": "GTX1650Ti CUDA",
            "media_redistributed": False,
            "training": False,
        },
    )
    print([{k: a[k] for k in ["id", "bytes", "measurements"]} for a in artifacts], flush=True)


if __name__ == "__main__":
    main()
