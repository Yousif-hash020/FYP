# NeuroProctor facial diagnostics

Current local runtime patch: **0.3.1**. **164 tests pass**, including actual CPU/CUDA model execution. The patch closes confirmed temporal observations before a long-gap reset; model weights, thresholds and public payload shapes are unchanged. The old 0.3.0 wheel is retained. No shared application or Git changes were made.

[Current evidence](model_cards/OPTIMIZATION_PASS_05.md) | [Integration handoff](handover/CODEX_FACE_PIPELINE_HANDOFF.md) | [Next action](reports/NEXT_ACTION.md) | [Checkpoint](reports/optimization_progress.json)

No facial module is qualified for examination decisions. Retained independent results: face 84.43% F1 on 240 photographs (different scope from the failing original confidence gate); head 83.10% macro-F1 with insufficient identity/class coverage; verification 3.29% FAR and 78.75% end-to-end acceptance. Verification's dominant failure is real background people in both reference and probe captures. Gaze and PAD remain disabled. No accuracy gains are claimed for the temporal patch.

The latest wheel is `.local/package/neuroproctor_face_pipeline-0.3.1-py3-none-any.whl`; [package evidence](reports/package-build.json) records its hash and isolated installed CPU/CUDA smoke. It contains no model weights, biometric media or embeddings. Existing authorization, session isolation, uncertainty and cleanup remain required. Core defaults remain YuNet320/.7 plus dlib; optional research adapters do not imply examination enablement.

From this directory, use the existing `../.local_ai_staging/sania_surveillance/runtime/Scripts/python.exe`. Run `-m pytest` after substantive runtime changes, and `scripts/verify_bundle.py` to verify the sealed handoff. The consent-based collection template and validator are preparation only: no participant approval, capture or qualification has occurred. Preserve opened final cohorts and do not tune on them.
