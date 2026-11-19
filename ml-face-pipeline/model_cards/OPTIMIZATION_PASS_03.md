# Targeted facial AI pass03 - measured, not qualified

Date: 2026-10-31. All changes are owned research scripts, tests and evidence under `ml-face-pipeline/`. No neural training, new checkpoint, shared application edit, Git operation or model promotion occurred. Runtime source and package v0.3.0 remain unchanged. [Decisions](../reports/optimization-pass-03/qualification-decision.json), [progress ledger](../reports/optimization_progress.json), [next action](../reports/NEXT_ACTION.md).

## Small-face development audit and two resolution candidates

The same 72 development images contain 381 valid faces, including 243 small faces. Minimum face dimensions span 5-653px, median 22px. Maximum image count is 39, below the 512 output cap. The 24 reviewed missed-face crops mostly contain very small, blurred or occluded faces. Positive xywh-to-xyxy conversion, invalid-annotation handling, confidence-ranked one-to-one IoU .5 matching, top-left padding and original-pixel scaling were audited. No clear matching/scaling defect was found. Independent CPU ONNX versus actual CUDA raw graph outputs at both new sizes passed tolerance 2e-4.

| Configuration | Same-development F1 | Small recall at .35 | Actual CUDA FPS | P95 ms | Peak Torch MiB |
| --- | ---: | ---: | ---: | ---: | ---: |
| Existing 960/.35 | 85.29% | 73.25% | Not rebenchmarked | Not rebenchmarked | Not rebenchmarked |
| 1280/.40, development-selected threshold | 86.03% | 76.13% at .35 | 7.47 | 163.57 | 1127.98 |
| 1536/.35 | 85.56% | 78.19% | 5.69 | 187.56 | 1616.79 |
| 960+1536 scale-switch/.35 | 86.33% | See detailed report | Not claimed | Not measured | Not measured |

Peak sampled process RSS was 1030.21MiB at 1280 and 1050.36MiB at 1536. Peak sampled whole-device use was 1510.76/1971.85MiB respectively; this includes non-process allocations. Scale-switch fusion reuses cached native outputs, takes 960 boxes >=32px and 1536 boxes <32px, then global NMS .4. It requires two forwards in a real deployment; there is no measured fusion capacity claim. Threshold comparisons are development selection, not final accuracy.

Decision: do not promote these modest gains or open new detector finals. The retained fresh final F1 is 81.21%, event-bootstrap 95% CI 76.32-87.44%; its lower-bound >=80% gate still fails. The development gain does not establish that this confidence deficit is repaired. Earlier tiling and RetinaFaceR34 failures remain preserved rather than repeated. A third checkpoint search is not justified in this pass. Reports: [audit](../reports/optimization-pass-03/small-face-development-audit.json), [1280](../reports/optimization-pass-03/face-development-1280.json), [1536](../reports/optimization-pass-03/face-development-1536.json), [fusion](../reports/optimization-pass-03/face-scale-fusion-development.json).

## New subject-disjoint measured head benchmark

A new pinned BIWI mirror permits sparse ZIP member acquisition without downloading its roughly 6GB archives. Canonical publisher mapping prevents repeated sessions being mistaken for different people: 24 sequences represent 20 identities. One sequence per person is retained; four identities are development, 16 are final. Each person has one reference selected by minimum measured angle norm among the first ten frames and 25 hash-selected probes outside that reference pool. All 520 RGB inputs passed SHA256, decoded dimensions and cross-split decoded-pixel checks; there are zero cross-split pixel duplicates or canonical-identity overlaps.

The original publisher permits noncommercial university research/education. Mirror MIT metadata does not override these restrictions. Mirror revision is `130fdc991828b34292406dd3b12714f8ed1545cf`; per-member ZIP sizes/CRC and image SHA256 are verified, but original-author full-archive checksums were not verified. Upstream training/benchmark exposure cannot be excluded. This is locally unseen-identity evidence, not proof of complete model-training independence or deployment data rights. [Frozen source/protocol](../reports/optimization-pass-03/biwi-protocol.json), [selection](../reports/optimization-pass-03/biwi-selection.json), [integrity](../reports/optimization-pass-03/integrity.json).

Before any BIWI inference, pitch5 and the existing v0.3 pitch10 control were predeclared. On four development identities, they scored 75.74%/83.03% supported macro-F1. The original pitch5 model/signs/crop and its later final output are preserved. Only the predeclared pitch10 control was selected on development before final inference; no final threshold search occurred. This is an explicit departure from the original pitch5 candidate, justified by separate development evidence. [Frozen development choice](../reports/optimization-pass-03/head-biwi-development-choice.json).

The unchanged SCRFD640/.3 + 6DRepNet margin .15/signs [-1,1,1], thresholds yaw20/pitch10/roll20 achieved:

- **83.10% supported-six-class macro-F1**, 73.75% image accuracy, 400 probes from **16 new final identities**.
- Canonical identity-cluster bootstrap 95% interval **68.02-90.83%**, 2,000 resamples. This is not the old conditional image interval from one identity.
- Pitch/yaw/roll relative-angle MAE **2.78/3.42/2.59 degrees**, only on the 322 available attempts; unavailable attempts remain UNKNOWN in direction metrics.
- 78/400 UNKNOWN predictions: three unavailable references account for 75 probes; three more probe failures remain counted. No background face gate was bypassed or reference reselected.
- Original frozen pitch5 control: **59.26%** supported macro-F1 on this same final; retained diagnostically, not used for final selection.

| Direction | Precision | Recall | F1 | Truth count |
| --- | ---: | ---: | ---: | ---: |
| FORWARD | 100.00% | 72.97% | 84.38% | 111 |
| LEFT | 87.67% | 71.91% | 79.01% | 89 |
| RIGHT | 95.19% | 76.74% | 84.98% | 129 |
| UP | 73.68% | 77.78% | 75.68% | 36 |
| DOWN | 88.00% | 64.71% | 74.58% | 34 |
| TILTED | 100.00% | 100.00% | 100.00% | **1** |
| UNKNOWN | 0.00% | Unmeasured | 0.00% | **0** |

The one TILTED success materially raises macro-F1: averaging the five common directions yields **79.72%**, reported as a post-evaluation descriptive diagnostic, not a replacement gate. Individual-person supported F1 spans 0-100%; the three unavailable-reference identities score zero. The initial 89.07% result from one Pointing04 person is retained separately and must not be presented as the cross-identity score. Full confusion matrix, per-person statistics, relative angular errors and uncertainty are in [final head results](../reports/optimization-pass-03/head-biwi-final.json).

Actual CUDA detector+head inference averaged **27.33FPS**, P95 **41.55ms**, peak Torch **292.44MiB**, sampled peak process RSS **1358.09MiB**, whole-device use **865.25MiB**. The separate five-image real CPU check averaged **1.89FPS**, P95 **666.28ms**, peak sampled process RSS **1008.45MiB**, including its cold first call. It verifies actual CPU functionality/runtime, not CPU accuracy equivalence or multicamera capacity. These are detector+head still-image workloads, not the combined application. [CPU evidence](../reports/optimization-pass-03/head-biwi-CPU-runtime.json).

Decision: the point macro target is measured on supported classes, but broad head qualification remains incomplete because of class sparsity, unavailable references, population uncertainty and domain/provenance limitations. This calibrated-relative-still protocol uses a labeled reference; it does not prove that the existing unlabeled neutral-video calibration will succeed. The previous video all-UNKNOWN result remains valid. No runtime default or wheel changed.

## Verification availability and independent security failure

On 182 cached LFW development images, all models and inputs passed integrity checks: 130 valid features, 52 genuine multiple-face refusals, no missing models/inputs, download failures or inference runtime errors. The initial missing-pyarrow import was repaired by loading the existing owned dependency overlay before import, without shared environment changes. No threshold or target crop can make a refused reference valid. [Availability diagnosis](../reports/optimization-pass-03/verification-availability-development.json).

The new BIWI protocol uses whole RGB frames and the exact cached SCRFD640/.3 detections. It never crops to the labeled person or bypasses bystanders. Four development identities selected cosine threshold **.32928342652335696** under development empirical FAR<=.1%; this threshold was frozen before the 16-identity final. There are 400 genuine attempts, 322 scored, and 6,000 impostor attempts, 3,864 scored.

- FAR **3.29%** (127/3864), FRR **2.17%** (7/322), scored TAR **97.83%**.
- End-to-end genuine TAR **78.75%** (315/400); FTE **19.50%** (78/400).
- Identity-bootstrap 95% FAR **0.05-10.52%**, end-to-end TAR **60.00-96.75%**. Pair Wilson intervals are descriptive, not independent-population security evidence.
- All 81 image-level failures (three references and 78 probes) were single-face refusals, with no missing-weight/input/download or other model-runtime blocker. Reference failures propagate to the genuine attempt denominator.
- A predeclared old LFW threshold control gives FAR **0.104%**, FRR **3.42%**, end-to-end TAR **77.75%**. It remains a diagnostic control, never a new selection from final results. The earlier 300-identity LFW end-to-end TAR **49.92%** remains unchanged.

Both the selected new FAR<=1% and end-to-end TAR>=95% gates fail. Sixteen correlated people would still be inadequate to certify rare deployment error even if no errors were observed. Reference/probe identity pairing, all failures and controls are in [final verification](../reports/optimization-pass-03/verification-biwi-final.json). SFace feature extraction on CPU with cached detection has P95 **41.15ms** and mean **38.58FPS**; it excludes detector work and is not end-to-end capacity. No embedding vectors persisted. Verification remains disabled.

## Gaze strategy and PAD

The gaze audit separates camera target vectors from eye-in-head rotation, anatomical pupil center and screen attention. Existing development labels contain CENTER16/DOWN18/RIGHT13/LEFT13; UP and UNKNOWN are absent. Camera calibration/distortion metadata exists and metric normalization is validated; participant/session screen calibration and anatomical iris truth are absent. Median annotated eye-corner width is 55.49px, which does not establish iris or screen-gaze accuracy. Head's retained subject-relative LEFT/RIGHT labels are not interchangeable with gaze camera-vector LEFT/RIGHT; an explicit rotation/vector conversion is required. No public labels/signs changed. Prior candidate and bias failures are not retried. Retain L2CS as a **57.29% unqualified diagnostic**; no exact-screen or misconduct inference. [Strategy audit](../reports/optimization-pass-03/gaze-strategy-audit.json).

PAD weights and licensed NUAA research inputs are present and have executed on CPU/CUDA. Available approved instructions make PAD conditional; an unconditional mandate and numerical APCER/BPCER/ACER gates are not established. The preserved nine-ID print-only diagnostic has zero scored errors in 97/136 frames, 39 unavailable. Its conservative unavailable-as-error APCER/BPCER bounds are 11.84%/50%, not security qualification. Replay, masks, unseen devices and upstream overlap remain unvalidated. There is no current model/download/runtime blocker; the missing criteria and representative attack scope are the blockers. Keep PAD disabled and stop repetitive searches. [PAD audit](../reports/optimization-pass-03/pad-scope-availability.json).

## Compatibility, regression and handoff

**134 tests passed**, seven expected fixed-shape tracing warnings, 35.08s: original125 plus nine new protocol/parity cases. Actual positive/negative checks cover measured-coordinate conversion, invalid rotations, canonical repeated identities, unavailable references, duplicate fusion keypoint/box preservation, unbounded-size rejection and actual CUDA-versus-CPU raw graph outputs. [Executed regression log](../reports/optimization-pass-03/regression.log).

All 216 previous report files and 86 protected shared files were unchanged at final audit. Model inventory is unchanged. Pass cache is about563MiB; combined declared transfer caps are400MiB within the512MiB pass allowance. The first acquisition reached its1200s wall cap; one frozen-selection resume reused312 verified images and fetched74,955,733 additional bytes. Failed original log is retained. No full archives, new model weights or training were needed. GPU returned to0%/179MiB whole-device use without stopping other applications. Full source/model/wheel consistency is checked by `scripts/verify_bundle.py --seal` after final writes.

Antigravity should retain the existing v0.3.0 wheel and public API, authorization, session isolation and cleanup. 1280/1536 prototypes remain research-only and are not packaged adapters. No shared backend/frontend/RTC/service integration changes are requested. All examination flags remain off. Existing full combined video throughput remains8.85-9.71FPS; this pass establishes no30-stream support. Next work requires representative new development/qualification data and approved security criteria, not further tuning on these opened finals.
