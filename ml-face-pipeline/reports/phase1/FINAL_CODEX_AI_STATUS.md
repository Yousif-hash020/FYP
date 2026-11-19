# Final Codex facial AI status

Client date: 2026-10-30. Hardware: ASUS TUF Gaming F15 FX506LI, i5-10300H (4C/8T), ~32 GiB RAM, GTX 1650 Ti 4 GiB, driver 617.42, torch 2.9.1+cu126. Artifacts/hashes: [manifest](../model_cards/artifacts.json). No training or application promotion was performed.

Working code, real local inference, GPU optimization, focused tests, video evidence, source wheel and owner integration handoff are delivered. Independent model qualification and application rollout are incomplete. This status does not mark unfinished ML acceptance as complete.

| Module | Functional status | Independent qualification | Application use |
| --- | --- | --- | --- |
| YuNet face detection | FUNCTIONAL_TEST_PASSED; measured FP32 CUDA optimization and export | EVALUATION_INCOMPLETE: no independent IoU-labeled holdout | Disabled / owner integration pending |
| dlib 68 landmarks | FUNCTIONAL_TEST_PASSED, CPU | EVALUATION_INCOMPLETE: no human coordinate ground truth; rights review | Disabled / owner integration pending |
| Geometric head pose | FUNCTIONAL_TEST_PASSED, calibration/state/synthetic geometry | EVALUATION_INCOMPLETE: independent directional F1 and angle error absent | Private diagnostic only |
| Eye/pupil approximation | FUNCTIONAL_TEST_PASSED, conservative UNKNOWN | EVALUATION_INCOMPLETE: no independent labels; high demo UNKNOWN coverage | Private diagnostic only |
| Face verification | Adapter software tests passed; real SFace acquisition blocked | EVALUATION_INCOMPLETE: TAR/FAR/FRR/EER unmeasured | Disabled / MODEL_NOT_CONFIGURED |
| MiniFASNetV2 PAD | MODEL_AVAILABLE; FUNCTIONAL_TEST_PASSED on CPU/CUDA | EVALUATION_INCOMPLETE: APCER/BPCER/ACER and attack protocols absent | Disabled / UNQUALIFIED offline only |

83 pytest cases pass, eight controlled perturbations pass, 140 video frames execute, all six detector modes match reviewed count labels on 11 reused frames. Final FP32 CUDA detector 131.51 FPS vs OpenCV CPU 98.07; combined sampled core pipeline 36.66 / 46.03 inverse-mean FPS. Not 30-stream capacity or a live-service SLA. FP16 was slower and not selected. CPU remains reasonable for optional PAD batch one.

No independent face/head/eye F1>=0.80 claim is made. Count-only demo correctness, synthetic sign tests, publisher scores and numerical parity do not satisfy that gate. No model is EXPERIMENTAL_READY or PRODUCTION_ACCEPTED on accuracy/security evidence. PRODUCTION_NOT_ACCEPTED applies to every module. Model hashes, current hardware, timings, unknown coverage and limitations are recorded in the module reports and JSON evidence.

No training/fine-tuning ran. Pretrained inference is working for face/landmarks/PAD; pose/eye are deterministic algorithms. Qualified development/holdout data must be admitted before deciding whether training is warranted. Independent data preparation code is ready, but EYEDIAP/OULU access is restricted, Columbia's parsed official download section lacks a dataset link, and BIWI official page returned 403. SFace's bounded official download timed out. Source/media/predictor permissions remain explicit. No access request/email, large archive, framework/driver reinstall or cloud job occurred.

All implementation edits stay in ml-face-pipeline; 86 protected owner files match the baseline. Shared phone/person/tracking/LiveKit/backend/frontend/migrations and Git ownership are preserved. Precise owning integration changes are proposed, not silently applied. Next gates: rights-cleared independent data; subject/session/device-aware evaluation; threshold calibration for identity/PAD; shared schema/authorized reference work by Antigravity; then a separate controlled integration decision. [Canonical handoff](../handover/CODEX_FACE_PIPELINE_HANDOFF.md).
