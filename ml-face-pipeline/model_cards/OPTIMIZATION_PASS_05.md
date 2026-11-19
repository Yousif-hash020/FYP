# Facial qualification blocker resolution — pass 05

2026-10-31. Runtime patch **0.3.1**, **164 passing tests**, zero model promotions. Qualification remains incomplete. Previous evaluation evidence and the 0.3.0 wheel are retained. All work is confined to `ml-face-pipeline`.

Verification attribution now separates overlapping failures. The 400 genuine attempts contain:

| Disjoint outcome | Attempts | Share of all attempts |
| --- | ---: | ---: |
| Accepted | 315 | 78.75% |
| Both reference and probe unavailable | 75 | 18.75% |
| Probe alone unavailable | 3 | 0.75% |
| Scored similarity rejection | 7 | 1.75% |

All **81 failed source images** (three references and 78 probes) were visually reviewed: they contain actual background people. These are genuine violations of the exactly-one-authorized-face requirement. Earlier development-cohort duplicate/object detections do not explain these final-cohort images. A missing reference embedding affects 75 attempts, but every associated probe also fails. Repairing references alone therefore leaves availability at **80.5%**; repairing probes alone yields **81.25%**. Neither is a measured acceptance improvement. The next intervention must provide clean, independently consented **references and probes**, retaining every attempted capture and refusal.

FAR remains **127/3864 = 3.29%** among scored impostors; scored genuine FRR is **7/322 = 2.17%**. End-to-end genuine rejection/unavailability is **85/400 = 21.25%**, versus scored FRR's smaller denominator. The FAR <=1% gate remains failed. No threshold was weakened, reference or probe selected from final results, or real bystander suppressed. Full attempt-level provenance is in [verification-every-attempt.json](../reports/optimization-pass-05/verification-every-attempt.json); [category accounting](../reports/optimization-pass-05/verification-category-summary.json) records overlapping components separately.

No face-not-detected, alignment-shape/runtime, contrast-standard-deviation or invalid-feature errors were observed in the cached execution. This does not establish perfect quality/alignment: 78 attempts never reached those checks; independent blur, minimum face size and alignment-correctness truth is absent. The seven scored rejects are measured similarity outcomes, without proven embedding/alignment causality. No fresh final inference or threshold search was performed.

The original face “event” gate clusters **49 WIDER still-image scene categories**. It does not measure temporal observation events. Its F1 **81.21%**, category-bootstrap 95% CI **76.32–87.44%**, still fails the established 80% lower-bound gate. The newer 240-photo/235-photographer result, **84.43%**, CI **80.25–88.21%**, is a different population and clustering scheme. Small faces form **70.06%** of WIDER truth versus **10.48%** of the newer cohort. WIDER small-face recall is **68.18%**, with **833/901** misses on small faces. Differences cannot be attributed solely to bootstrap units. Rejected fusion was not retried; no new face accuracy or throughput is claimed.

A real temporal lifecycle defect was fixed. `TemporalState.update()` discarded a confirmed interval when a discontinuity triggered reset. `FacePipeline.process_frame()` also reset state before the helper saw long gaps. Both now close confirmed observations at their **last observed timestamp**, without assigning evidence to the gap. Valid long-gap pipeline frames return one END; a new interval must independently reconfirm. The standalone helper handles discontinuities, while pipeline replay/out-of-order timestamps remain rejected. Unconfirmed intervals emit no END. Unavailable-input/error handling, authorization, session isolation, event fields and default `emit_temporal=False` are preserved. Session close/expiry is still cleanup, not a new END-delivery guarantee.

The helper reproduced four failures before repair; two additional pipeline regressions reproduced the outer reset defect. Final regression: **164 passed, seven tracing warnings, 34.67 seconds**. The additional pipeline tests cover both default and shorter configured gaps, no duplicate END, isolated sessions and retained replay rejection. The final installed wheel executed actual SCRFD, 6DRepNet and transient SFace extraction on **CPU and CUDA**, plus gap closure through the real pipeline. Only `temporal.py` and `pipeline.py` differ from the old wheel's runtime members. See [package record](../reports/package-build.json), [final regression](../reports/optimization-pass-05/regression-final.log) and [installed smoke](../reports/optimization-pass-05/installed-final-smoke.json). This verifies behavior and compatibility, not temporal detection accuracy.

Independent video evaluation could not be admitted. The [ChokePoint publisher](https://arma.sourceforge.net/chokepoint/) links the [author's archive](https://zenodo.org/records/815657); README and eye/person annotation archive were downloaded and MD5-verified, with research terms retained. The selected archive nests a compressed camera archive whose JPEGs are unordered. The initial 4 MiB prefix yielded 74 unordered frames, unsuitable for consecutive-miss statistics. A bounded range continuation timed out (`httpx.ReadTimeout`); metadata HEAD returned HTTP 200 with Retry-After 60. The frozen 600-frame selection has no complete admitted manifest or verified whole-parent archive hash. **No event recall, false-event, consecutive-miss, video stability or session error result was generated.**

The prepared evaluator requires complete admission, preserves native timestamps and unknown annotation gaps, and distinguishes native input from derived half-resolution/half-exposure variants. Eye-containing detection is a scoped diagnostic, not IoU face-box qualification; synthetic dimming is not real poor-light evidence. Independent rotation labels, webcam domains and session coverage remain missing. Download-worker repair and evaluator preparation are not successful dataset admission. Exact failure, frozen selection and continuation are in [video-data-blocker.json](../reports/optimization-pass-05/video-data-blocker.json).

The frozen head model remains **83.10%** macro-F1 across 16 final people, identity-bootstrap 95% CI **68.02–90.83%**. Existing counts are:

| Truth class | Frames | Distinct people |
| --- | ---: | ---: |
| FORWARD | 111 | 16 |
| LEFT | 89 | 16 |
| RIGHT | 129 | 16 |
| UP | 36 | 12 |
| DOWN | 34 | 11 |
| TILTED | 1 | 1 |
| UNKNOWN | 0 | 0 |

All 20 BIWI and 15 Pointing people are already opened. No new source met independent head-angle and identity requirements; no new head accuracy/stability was measured. The reproducible fallback is [qualification-capture-template.json](../evaluation/qualification-capture-template.json), checked by `scripts/validate_capture5.py`. It starts with **two separate development people, two sessions each**, neutral calibration, three stable three-second episodes per supported direction, both tilt signs, transitions and explicit unknown cases. It requires separate calibrated rotation instrumentation, synchronization, uncertainty and marker-to-head validation; pose prompts or model predictions are not ground truth. It specifies whole-frame face/quality annotations and clean reference/probe capture as well.

Future qualification requires **100 fresh canonical people**, two sessions each, at least 300 separated episodes and 100 people per supported class, both tilt signs across 100 people and UNKNOWN cases across at least 30. These are coverage floors, not guaranteed precision. Freeze the model and protocol first; report person-cluster intervals and satisfy macro-F1/lower-bound >=80% plus the existing precision gate. Do not add people sequentially to an opened test until it passes. The empty, unapproved template was executed and correctly rejected; synthetic fixtures only test validator behavior. No participant consent, collection approval or recording was obtained or invented.

Gaze remains diagnostic-only. Before a new candidate, define camera-vector/eye-in-head/screen coordinates, record camera intrinsics/distortion and screen extrinsics, target geometry/timing, independently confirmed fixation, UP/UNKNOWN and representative subject/session coverage; obtain pupil/iris truth for any anatomical accuracy claim. Existing rejected candidates were not rerun.

PAD remains disabled. [PAD_ACCEPTANCE_PROPOSAL.md](../evaluation/PAD_ACCEPTANCE_PROPOSAL.md) is explicitly **not approved**. It proposes one-sided 95% upper APCER <=1% per approved attack/domain, BPCER <=5% and jointly valid ACER <=3%, with failed acquisitions retained and an approved independence/multiplicity plan. The existing nine-identity print-only evidence cannot qualify replay/masks/new devices. No mandate or human approval is inferred from these proposed values.

The integrity check preserves **304 previous report files, 86 protected shared files, 19 model artifacts and the original 0.3.0 wheel**. No neural training, new weights, shared application edits, commits or pushes occurred. The local 0.3.1 patch is available for owner review; no application integration was performed. All unqualified examination features remain off, and facial observations are never automatic proof of misconduct. Exact continuation is [NEXT_ACTION.md](../reports/NEXT_ACTION.md).
