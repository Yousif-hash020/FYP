# Head pose validation

Latest release check: seven declared-rotation geometry cases pass, including forward, left/right, up/down and both tilt signs, with maximum angular error below 0.01 degrees on mathematical projections. These bypass actual face/landmark prediction and do not measure human pose accuracy. The complete 16-case geometry receipt and remaining blockers are in [release validation](SPRINT25_RELEASE_VALIDATION.md). Diagnostics remain disabled.

Date: 2026-10-28. Scope: user-authorized complete AI integration work in the existing FYP project. This is an incremental evidence report; complete monitoring integration has NOT passed. Experimental detection requires independently verified per-class F1 >=0.80 plus functional, rights, leakage and security checks. Desired final precision/recall/F1 remains >=0.90. No automated misconduct verdicts.

The preserved dlib 68-point predictor loaded on CPU using dlib-bin 20.0.1.post1 (third-party PyPI binary wheel, not a maintainer-published wheel); DLIB_USE_CUDA is false. `monitoring.face` reuses one HOG detector/predictor per instance, derives camera intrinsics from actual frame dimensions, and keeps smoothing/calibration in separate OrientationState instances. Missing/multiple/poor-quality face input resets state and returns UNKNOWN; no default forward state or fabricated confidence.

Across two reference videos, 23/24 sampled frames decoded, 18 yielded 68 landmarks, and 5 returned NO_FACE. One terminal head-pose-video frame 488 could not decode; it is recorded as a media error. Blank input returned UNKNOWN. Calibration was not performed in the functional probe, so directional classification is not claimed validated. Per-session isolation/reset is unit-tested; independently labeled left/right/up/down/tilt, angular errors, occlusion/glasses and calibration stability remain unmeasured. Outputs are diagnostic only with confidence=null; no alert/UI pose is enabled.

Evidence: `face-diagnostics-functional-20261028.json`; command `python -m monitoring.face_probe`. No F1 is fabricated from landmark extraction success. Predictor source/data restrictions remain as documented in artifact validation.


Reproduction commands and dependency caveats: [AI_INTEGRATION_COMMANDS.md](AI_INTEGRATION_COMMANDS.md). Current cross-module status: [AI_FINAL_INTEGRATION_STATUS.md](AI_FINAL_INTEGRATION_STATUS.md). Machine evidence is in `ml/reports/`; logs/XML/screenshots are in ignored `artifacts/test-results/`. Unavailable metrics are not zero and unrun workflows are not passed.
