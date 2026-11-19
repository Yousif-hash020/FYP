# NeuroProctor facial diagnostics

Working isolated facial analysis on the current GTX 1650 Ti laptop. No application services or feature flags are changed. Face/head/eye model qualification is **EVALUATION_INCOMPLETE**; biometric verification and PAD stay disabled for application use.

The final scoped suite has 83 passing tests, plus eight executed controlled perturbations and 140 sampled video frames. These establish software behavior and local throughput, not independent model accuracy. Start with [the integration handoff](handover/CODEX_FACE_PIPELINE_HANDOFF.md), [status](reports/FINAL_CODEX_AI_STATUS.md) and [benchmark](reports/GPU_PERFORMANCE_BENCHMARK.md).

The package implements pinned YuNet inference using OpenCV CPU or exact-weight PyTorch CPU/CUDA, dlib 68 landmarks, geometric head pose, conservative pupil approximation, session state and neutral temporal diagnostics. Optional modules include actual MiniFASNetV2 CPU/CUDA diagnostics and an authorization-checked verification adapter. SFace weights were not acquired successfully, so real embedding verification is unavailable.

From the FYP repository root, use the existing isolated interpreter:

```powershell
$facePython = '.local_ai_staging/sania_surveillance/runtime/Scripts/python.exe'
Push-Location ml-face-pipeline
& "../$facePython" -m pytest
& "../$facePython" scripts/evaluate.py --run-id myrun
Pop-Location
```

The evaluation runner rejects an existing run ID, limits its work, checks free VRAM, and never opens a webcam or microphone. Read the [artifact manifest](model_cards/artifacts.json) before using local models. Acquisition scripts use pinned official sources and checksums; the dlib model is reused from staging. No dependencies, drivers or shared environments were changed.

An independently importable wheel was built without dependency installation at `.local/package/neuroproctor_face_pipeline-0.1.0-py3-none-any.whl`. Its hash and import check are in [package-build.json](reports/package-build.json). The wheel contains code and the vendored license, with no weights, images or embeddings. It requires compatible dependencies; the `any` tag does not make dlib/CUDA platform independent. CUDA 12.6 PyTorch is recorded in [requirements-evaluation.txt](requirements-evaluation.txt); do not install it over the API environment.

`configs/pipeline.json` records recommended private diagnostics settings; it is not an application configuration loader. Model cards, reports, acquisition manifests and source checksums accompany the package. `.local/` is ignored. No Git writes are performed.
