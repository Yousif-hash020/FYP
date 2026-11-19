# NeuroProctor facial diagnostics

Independent validation is complete. The pipeline is functional, but general face detection, landmarks, head pose, gaze approximation and identity security do not meet their declared full-scope screens. Only the predeclared single-large-clear-face subset meets its accuracy target. All real-exam features remain disabled.

Start with [independent validation](reports/independent-v1/INDEPENDENT_VALIDATION.md), [model inventory](reports/independent-v1/qualified-model-inventory.json) and [integration handoff](handover/CODEX_FACE_PIPELINE_HANDOFF.md). There are 95 passing tests, actual labeled evaluations on four public benchmark cohorts, independent-video GPU measurements and an installed wheel. No neural weights were trained.

The existing models and session-safe pipeline are reused. GPU face inference supports 320/640/960 inputs, with verified OpenCV/CPU/CUDA coordinate parity. The 960px candidate improves face recall but worsens landmark error; the 320px default remains unchanged. SFace weights are now verified and available, but its development threshold fails the held-out FAR screen. PAD remains unqualified and default-off.

Use the existing isolated interpreter from the FYP root:

```powershell
Push-Location ml-face-pipeline
& ../.local_ai_staging/sania_surveillance/runtime/Scripts/python.exe -m pytest
& ../apps/api/.venv/Scripts/ruff.exe check .
& ../.local_ai_staging/sania_surveillance/runtime/Scripts/python.exe scripts/verify_bundle.py
Pop-Location
```

The latest source wheel is `.local/package/neuroproctor_face_pipeline-0.2.0-py3-none-any.whl`; final checksum and target-install smoke evidence are in reports/independent-v1/package-build.json. Dependencies/model hashes/paths accompany the handoff. The wheel contains no weights or biometric media. Existing CUDA/Python dependencies were reused; a pinned h5py reader was added only under owned `.local/deps`. No shared services, drivers, phone/person/tracking files, database migrations, backend contracts or Git state were changed.

Independent evaluator scripts preserve frozen output and reject an existing result. Their commands/protocols are documented for a fresh study copy. Use the existing evidence for review; do not loop complete suites without a new reason. Older narrative evidence is archived under reports/phase1 and model_cards/phase1.
