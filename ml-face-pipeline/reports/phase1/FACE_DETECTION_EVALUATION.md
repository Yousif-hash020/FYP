# Face detection evaluation

Client date: 2026-10-30. Hardware: ASUS TUF Gaming F15 FX506LI, i5-10300H (4C/8T), ~32 GiB RAM, GTX 1650 Ti 4 GiB, driver 617.42, torch 2.9.1+cu126. Artifacts/hashes: [manifest](../model_cards/artifacts.json). No training or application promotion was performed.

Selected YuNet 2023mar FP32 SHA-256 `8f2383e4dd3cfbb4553ea8718107fc0423210dc964f9f4280604804ed2552fa4`, pinned Zoo revision `48b10fa505aeb51fbd127fc60a5c660040e823b7`. GPU preprocessing is BGR letterbox 320x320, float 0..255; inverse mapping returns original pixel coordinates. Score threshold 0.7 and NMS 0.3 are fixed diagnostic settings, not calibrated operating points.

The visually reviewed local demo manifest has 11 frames: two no-face and nine one-face; zero independently reviewed multi-face frames. One no-face prediction had been seen before review and is marked in the manifest. All six tested configurations returned the expected face counts. Count-only confusion matrix (truth rows/prediction columns; NO_FACE, ONE_FACE, MULTIPLE_FACES): `[[2, 0, 0], [0, 9, 0], [0, 0, 0]]`. Supported count-class P/R/F1 are 1.0 in this tiny reused sample; multi-face support is zero and its metric is null. **These are not face-box detection precision/recall/F1/AP and do not meet independent acceptance.** No IoU ground-truth boxes or independent face test set exists.

Actual integration cases also execute blank/no-face, one face, and a synthetic two-face composite. The two-face composite duplicates one crop and does not demonstrate independent multi-person robustness. Invalid frames, unavailable model files and hash mismatch are tested. A controlled eight-case perturbation run evaluates resolution, darkness, blur and eye occlusion as functional diagnostics only; see [video report](VIDEO_VALIDATION_REPORT.md).

FP32 CUDA vs OpenCV maximum box difference is 0.00004749 pixels and score difference 0.0000000596 on the selected frames. Final detector P50/P95 7.638/7.775 ms, inverse-mean 131.51 FPS. Actual device CUDA; zero fallback. Peak torch allocation 30,423,552 bytes, excluding CUDA context/other allocations.

Small/side-facing/partially obscured/dark faces across independent subjects remain unqualified. A valid no-face detection is count zero; runtime failure is null count, never an observed absence. No body/person conclusion is inferred. Status: FUNCTIONAL_TEST_PASSED; CUDA execution optimized for this candidate; independent EVALUATION_INCOMPLETE; PRODUCTION_NOT_ACCEPTED.
