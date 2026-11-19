# Facial landmark evaluation

Client date: 2026-10-30. Hardware: ASUS TUF Gaming F15 FX506LI, i5-10300H (4C/8T), ~32 GiB RAM, GTX 1650 Ti 4 GiB, driver 617.42, torch 2.9.1+cu126. Artifacts/hashes: [manifest](../model_cards/artifacts.json). No training or application promotion was performed.

Existing dlib 68 predictor SHA-256 `fbdc2cb80eb9aa7a758672cbfdda32ba6300efe9b6e6c7a299ff7e736b11b92f` loads with dlib 20.0.1. It remains at its original staging path and is not duplicated in the wheel. The predictor is CPU-only in this environment. One face detector result is reused by one predictor pass; head pose and pupils reuse the same original-pixel coordinates. No redetection per downstream core module occurs.

Actual model tests check shape (68,2), finite values and original-frame bounds. Missing/multiple faces bypass prediction; unavailable/invalid landmarks clear downstream pose and eye histories. There are 64 and 60 successful landmark frames in the two 70-frame samples. These counts indicate available outputs, not landmark accuracy. Conventional groups are available: jaw 0..16, brows 17..26, nose 27..35, eyes 36..47, mouth 48..67.

Head clip landmark P50/P95 2.201/2.714 ms; gaze clip 2.170/2.401 ms. Actual one-time predictor startup is 922.44 ms. No separate exclusive landmark RAM/VRAM figure is available; dlib uses CPU, and whole-process resources are reported in the benchmark.

No independently annotated landmark coordinates were acquired; normalized landmark error, occlusion accuracy and contour quality are unmeasured. Visual presence/format checks do not certify anatomical precision. MediaPipe was researched but not run; there is no evidence to replace this existing baseline or claim it is more accurate. Predictor training-data rights and extreme-pose/glasses/occlusion weaknesses remain. Status: FUNCTIONAL_TEST_PASSED, EVALUATION_INCOMPLETE, PRODUCTION_NOT_ACCEPTED; no training.
