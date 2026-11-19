"""Real, bounded CUDA probe; no dataset or model download and no training claim."""

import argparse
import importlib.metadata
import json
import platform
import time
from pathlib import Path


def run():
    import torch
    import torchvision

    if not torch.cuda.is_available():
        raise RuntimeError("CUDA unavailable")
    device = torch.cuda.get_device_properties(0)
    if device.total_memory < 3 * 1024**3:
        raise RuntimeError("Insufficient dedicated memory")
    free, total = torch.cuda.mem_get_info()
    if free < 512 * 1024**2:
        raise RuntimeError("GPU is busy; defer probe without stopping other services")
    # This tiny kernel probe needs much less memory than a detector training run.
    torch.cuda.set_per_process_memory_fraction(256 * 1024**2 / total)
    torch.manual_seed(24023)
    torch.cuda.reset_peak_memory_stats()
    started = time.monotonic()
    x = torch.randn((256, 256), device="cuda", requires_grad=True)
    loss = (x @ x.T).square().mean()
    loss.backward()
    if not torch.isfinite(loss).item() or not torch.isfinite(x.grad).all().item():
        raise RuntimeError("Nonfinite GPU math")
    kept = torchvision.ops.nms(
        torch.tensor([[0, 0, 10, 10], [1, 1, 9, 9]], device="cuda", dtype=torch.float32),
        torch.tensor([0.9, 0.8], device="cuda"),
        0.5,
    )
    if kept.tolist() != [0]:
        raise RuntimeError("Torchvision CUDA NMS failed")
    torch.cuda.synchronize()
    return {
        "status": "GPU_SMOKE_PASS",
        "python": platform.python_version(),
        "packages": {
            n: importlib.metadata.version(n)
            for n in ("torch", "torchvision", "numpy", "pillow", "safetensors")
        },
        "gpu": device.name,
        "compute_capability": [device.major, device.minor],
        "cuda_runtime": torch.version.cuda,
        "dedicated_bytes": total,
        "free_bytes_before": free,
        "peak_allocated_bytes": torch.cuda.max_memory_allocated(),
        "elapsed_seconds": time.monotonic() - started,
        "training_performed": False,
        "model_acceptance": "NOT_TRAINED",
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    try:
        result = run()
    except (ImportError, RuntimeError) as exc:
        result = {"status": "GPU_SMOKE_BLOCKED", "reason": str(exc), "training_performed": False}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(json.dumps(result, indent=2))
    raise SystemExit(0 if result["status"] == "GPU_SMOKE_PASS" else 2)
