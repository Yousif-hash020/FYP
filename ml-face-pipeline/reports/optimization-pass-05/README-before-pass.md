# NeuroProctor facial diagnostics

The v2 improvement study is complete: faceF1 82.3%, six-point landmarkNME3.96%, headmacroF1 77.6%, gazesupportedmacroF1 57.3%, SFaceFAR0.18%/end-to-endTAR98.9%. Native68 landmarks still fail their screen. Face confidence bounds and verification security evidence remain insufficient for full qualification. PAD accuracy is unmeasured. No exam features are enabled; no weights were trained.

[Current results](reports/independent-v2/INDEPENDENT_VALIDATION.md) · [Integration handoff](handover/CODEX_FACE_PIPELINE_HANDOFF.md) · [GPU results](reports/independent-v2/GPU_PERFORMANCE.md). All109 automated tests pass, including the original95. V1 evidence is immutable. Core defaults remain YuNet320/.7 +dlib; optional SCRFD/FAN/learned head/gaze constructors support private research only. Existing authorization, calibration isolation, uncertainty and cleanup remain in force. The64x64 detail check fixes scale-sensitive blur rejection.

Use the existing `../.local_ai_staging/sania_surveillance/runtime/Scripts/python.exe` from this directory. Commands: `-m pytest`, `scripts/verify_bundle.py`. Ruff is `../apps/api/.venv/Scripts/ruff.exe`. V2 evaluation commands/protocols are documented in the handoff and reject existing results. Do not rerun opened tests to choose new thresholds.

Latest source wheel: `.local/package/neuroproctor_face_pipeline-0.3.0-py3-none-any.whl`; checksum/install evidence is in reports/independent-v2/package-build.json. Weights, media and embeddings are excluded. Shared application/Git ownership remains with Antigravity. No shared files, driver or framework were edited/installed.
