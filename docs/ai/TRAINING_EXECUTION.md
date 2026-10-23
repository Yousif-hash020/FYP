# Priority AI training workstream

Authority: [2026-10-23 user scope amendment](../specifications/AI_PRIORITY_AND_VIDEO_ONLY_SCOPE.md).
Source SHA-256: `766dd6cd0ec205010e04e680120003fd4ec6f52959d4ddc29425269a37ad2371`.
This advances alongside software Sprint 14 and the removal of application audio.

## Environment and installation plan

Live inspection on 2026-10-23: NVIDIA GTX 1650 Ti, 4096 MiB dedicated VRAM,
driver 617.42; GPU reported idle with 0 MiB used. System RAM is 31.84 GiB,
17.11 GiB free at inspection. C: has 66.02 GiB free; D: has 60.36 GiB free.
The earlier approximately 120 GB free estimate is not current. D: is the
128 GB NVMe device; C: is the 512 GB SATA device.

Created `D:\NeuroProctorML\.venv` with the existing CPython 3.12.14 interpreter.
Datasets, caches, checkpoints and experiment outputs belong under
`D:\NeuroProctorML`, outside Git and the production API environment.

Pin PyTorch 2.9.1 CUDA 12.6 with torchvision 0.24.1, NumPy 2.2.6, Pillow 12.0.0
and safetensors 0.7.0 in `ml/pyproject.toml`. No torchaudio, Ultralytics,
TensorFlow, full CUDA SDK, driver change or production API upgrade is needed.
The [official version matrix](https://pytorch.org/get-started/previous-versions/)
lists the paired CUDA wheels. Driver backward compatibility is described by
[NVIDIA](https://docs.nvidia.com/deploy/cuda-compatibility/minor-version-compatibility.html).
Actual CUDA kernels, torchvision NMS, finite gradients and peak allocation must
be tested after installation; version compatibility alone is not a passing GPU smoke.

```powershell
$env:UV_PROJECT_ENVIRONMENT = 'D:\NeuroProctorML\.venv'
$env:UV_CACHE_DIR = 'D:\NeuroProctorML\cache\uv'
& "$env:APPDATA\Python\Python314\Scripts\uv.exe" sync --project ml --frozen
D:\NeuroProctorML\.venv\Scripts\python.exe -m pip check
```

`uv sync` needs a generated, reviewed `ml/uv.lock` first; no claim of installation
or training is made merely from this plan. The CUDA wheels are large. Proposed
combined envelope: up to 8 GiB downloaded (framework, metadata, bounded images,
official 13.4 MB detector weights), at most 18 GiB working disk, leaving 20 GiB
free on D:. The inherited Part 12 large-download approval remains applicable.
No paid service or real student collection is included.

## First bounded experiment

Mobile phone detection first. Candidate baseline: torchvision SSDLite MobileNetV3,
a compact detector whose [official model page](https://docs.pytorch.org/vision/0.24/models/generated/torchvision.models.detection.ssdlite320_mobilenet_v3_large.html)
documents 3.44M parameters and a 13.4 MB COCO checkpoint. These published figures
are not measurements on this machine and are not phone-model acceptance metrics.
Code is BSD-3-Clause; pretrained data-derived terms require a separate record.
The [torchvision weights notice](https://docs.pytorch.org/vision/stable/models.html)
expressly distinguishes those terms from the code license.

YOLOX Nano/Tiny ([official source](https://github.com/Megvii-BaseDetection/YOLOX),
Apache-2.0 code) remains a comparison candidate. Its Windows training pipeline and
checkpoint terms are not yet validated. Ultralytics describes AGPL/enterprise
options in its [license page](https://www.ultralytics.com/license); no project
relicensing, paid license or Ultralytics installation is assumed. Architecture
selection is provisional until local memory/latency/validation measurements exist.

`ml/configs/phone-pilot.json` bounds the first run to 256 training images,
64 validation images, 320 pixels, batch 2, accumulation 2, at most 3 epochs,
200 optimizer steps or 600 seconds, whichever comes first. GPU allocation is
capped at 3072 MiB, loader workers 0; stop on OOM, nonfinite loss or storage floor.
FP32 is the initial baseline; AMP can be enabled only after a finite-gradient
probe. No automatic enlargement or unlimited retries. Resume retains the original
step/time budget. Validation selects checkpoints; independent test data stays sealed.

## Acceptance

No model has been trained, evaluated or accepted at this planning checkpoint.
No score may be inferred from software tests or pretrained published benchmarks.
The first short run is an engineering pilot, not a quality claim. Independent
real webcam video, subject/session separation, annotation review and deployment
rights remain required. Image accuracy and IoU-conditioned box precision,
recall/F1 each target >=0.90; AP50/AP75/mAP50:95 and small-object AP are reported
separately. Video event F1, false alerts per exam hour, duration and latency must
be measured on a frozen independently labeled real-video corpus. Missing evidence
keeps acceptance false. Registry imports remain experimental/quarantined until
its existing independent approval gates pass.
