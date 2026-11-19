# Presentation attack detection evaluation

Client date: 2026-10-30. Hardware: ASUS TUF Gaming F15 FX506LI, i5-10300H (4C/8T), ~32 GiB RAM, GTX 1650 Ti 4 GiB, driver 617.42, torch 2.9.1+cu126. Artifacts/hashes: [manifest](../model_cards/artifacts.json). No training or application promotion was performed.

PAD remains in approved Sprint 14 scope. Selected offline research checkpoint: MiniFASNetV2 `2.7_80x80_MiniFASNetV2.pth`, pinned revision `b6d5f04ad78778917853b25c778acef6d5626d15`, SHA-256 `a5eb02e1843f19b5386b953cc4c9f011c3f985d0ee2bb9819eea9a142099bec0`, 1,849,453 bytes. [Official source](https://github.com/minivision-ai/Silent-Face-Anti-Spoofing/tree/b6d5f04ad78778917853b25c778acef6d5626d15), Apache-2.0; unmodified architecture and full license are retained. Exact Git blob, file size and SHA are checked before restricted `torch.load(weights_only=True)`, then strict state-dict loading. No arbitrary checkpoint or executable model code is fetched at runtime.

Preprocessing matches the inspected source: BGR, crop scale 2.7 with boundary shifts, 80x80, float 0..255 **without dividing by 255**, three logits/softmax, publisher class 1 bona-fide. Output is raw `1 - score[class1]`, not a calibrated attack probability or liveness verdict. Invalid/tiny crops reject. CUDA unavailable/OOM has CPU fallback; optional pipeline failure preserves core face analysis.

Real checkpoint inference passed on CPU and CUDA. Ten timed calls/device after two warmups: CPU P50/P95 9.215/9.916 ms, 107.12 FPS; CUDA 9.319/10.263 ms, 106.94 FPS. CPU remains the conservative batch-one recommendation: v1 was faster on CPU and v2 is effectively tied. GPU compatibility is measured, not automatic speed superiority.

One screen-demo crop gives raw score 0.927024 on CPU and 0.927024 on GPU. This is not a labeled physical replay trial. No genuine/print/phone-display/monitor-display/replay protocol has been executed, so tested attack types is empty and APCER/BPCER/ACER/calibration/cross-device generalization are null. No mask/3D/deepfake capability is inferred from the checkpoint name.

[OULU-NPU](https://sites.google.com/site/oulunpudatabase/welcome) offers subject-disjoint print/replay protocols but requires institutional EULA processing. No request or email was sent. No dataset was substituted with upstream predictions. PAD is disabled by default and returns UNQUALIFIED in explicit offline diagnostics, with decision null. Status: FUNCTIONAL_TEST_PASSED, EVALUATION_INCOMPLETE, PRODUCTION_NOT_ACCEPTED. No training or threshold selection.
