# Facial pipeline automated test results

Client date: 2026-10-30. Hardware: ASUS TUF Gaming F15 FX506LI, i5-10300H (4C/8T), ~32 GiB RAM, GTX 1650 Ti 4 GiB, driver 617.42, torch 2.9.1+cu126. Artifacts/hashes: [manifest](../model_cards/artifacts.json). No training or application promotion was performed.

Final scoped pytest run: **83 passed in 5.72 seconds**, no failures/skips. Preserved output [core-tests-final.log](core-tests-final.log), JUnit [core-tests-final.xml](core-tests-final.xml). Earlier 61- and 75-case results remain as history, not additional independent sample counts. The final run covers 73 unit cases and 10 real-model/backend integration cases. Ruff lint/format checks passed. Only owned code was changed; no broad repeated shared-app suite was run.

| Area | Executed evidence | Limit |
| --- | --- | --- |
| Detection | Real YuNet CPU/eager CUDA/compiled CUDA vs OpenCV; blank/one-face/synthetic two-face; invalid frames; wrong hashes | Not independent IoU accuracy; no real crowd benchmark |
| Landmarks | Actual dlib model returns 68 finite in-frame points; missing/multiple bypass; history reset on landmark loss | No human landmark-error labels |
| Pose | 21 analytic angle/direction projections, three resolutions; unstable/uncalibrated/invalid tests | Same synthetic geometry; not human directional F1 |
| Pupils | 15 generated eye directions/roll cases, six failure modes | No real glasses or labeled eye-gaze benchmark |
| State/security | Scope authorization before/after inference; tenant isolation; threads/capacity, expiry, cleanup, replay, sampling, timers | Model execution serialized; no 30-stream claim |
| Verification | Five explicit fake-backend cases incl. similarity/no-decision and unauthorized reference access | SFace absent; no real genuine/impostor accuracy |
| PAD | Real checkpoint CPU/CUDA execution, invalid crop, optional failure isolation | No bona-fide/attack protocol; security metrics absent |
| GPU failures | Injected CUDA OOM at startup and inference reconstructs a real CPU model | No destructive hardware exhaustion test |
| Existing contract | Real FrameObservation validates honest NOT_ANALYZED mapping | Positive pose publication blocked by current confidence/schema mismatch |
| Data preparation | Rights/labels gate before image read, hash/image checks, grouped/duplicate/near-duplicate leakage and path escape tests | Synthetic fixtures; no dataset or legal/model acceptance |

Additional executed script: eight actual-frame controlled transformations, passed conservative no-calibration/darkness/occlusion assertions. Separate final benchmark: six detector modes x11 face-count frames, two x70 sampled video frames, 12 PAD calls/device (two excluded warmups). None of these is an independent accuracy acceptance set. Real glasses, natural blink labels, physical print/replay, real SFace pairs, side/occlusion/lighting performance across independent people remain unexecuted and are not marked PASS.

The wheel was built without dependencies and imports from its extracted directory; [package evidence](package-build.json). Protected-file integrity check: 86 hashes unchanged, [ownership-check.json](ownership-check.json). No Git write operations or owner service restarts. No face training performed. Functional tests pass, independent model validation is incomplete, production acceptance false.
