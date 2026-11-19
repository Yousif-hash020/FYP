# Phone detection results

Latest release audit reverified the existing artifact hash and recomputed precision 38.2353%, recall 40.6250%, F1 39.3939% from retained TP/FP/FN 26/42/38. This is reconciliation of the same reused development cohort, not a new inference or independent acceptance run. Phone remains disabled. [Exact audit and blockers](SPRINT25_RELEASE_VALIDATION.md).

Date: 2026-10-28. Scope: user-authorized complete AI integration work in the existing FYP project. This is an incremental evidence report; complete monitoring integration has NOT passed. Experimental detection requires independently verified per-class F1 >=0.80 plus functional, rights, leakage and security checks. Desired final precision/recall/F1 remains >=0.90. No automated misconduct verdicts.

Imported YOLOv12s phone detector, SHA256 `c9edee36f87fb8d450c1608f9e2bd88a7c3f16e5351c1cbdc7079de5ff470d2a`. Restricted loading, CUDA and CPU video inference pass. It supports phone class 0, not person detection.

Existing reviewed development dataset: SHA256 `2d105780f9be0771cbae2003b4d1c93b7fc8945dc8a311c2c9003b468406741d`, 62 validation images, 64 phone boxes; 37 positive/25 negative images. The cohort was used by earlier experiments and is NOT a fresh acceptance set. The original 8 test images remain unopened. Upstream training overlap remains unverified. One GPU pass retained predictions at score >=0.001; validation-only threshold comparison was frozen to 0.1/0.25/0.5/0.75/0.8. Selected score threshold: 0.5.

| Metric | Development result |
|---|---:|
| Precision | 0.382353 |
| Recall | 0.406250 |
| F1 | 0.393939 |
| AP50 | 0.315398 |
| mAP50:95 | 0.227527 |
| TP / FP / FN | 26 / 42 / 38 |
| Small-phone recall | 0 / 21 |

Object-detection TN is undefined, not zero. AP uses the repository's 101-point single-class matching implementation, without COCO crowd/area rules; it is not asserted equivalent to full COCOeval. Small means normalized GT area <0.01 at the fixed 320px reference. Thirteen collapsed low-confidence candidate boxes were rejected and counted. The first validation attempt exposed this geometry issue; its failure log is retained, and three targeted adapter regressions now cover it.

Status: DEVELOPMENT_BELOW_80_PERCENT; independent acceptance status INSUFFICIENT_EVALUATION_DATA. Experimental integration disabled. No export, automatic promotion or training. Historical 79.87%/other phone scores are not results for this artifact/run. Evidence: `sania-phone-development-evaluation-20261028.json`.


Reproduction commands and dependency caveats: [AI_INTEGRATION_COMMANDS.md](AI_INTEGRATION_COMMANDS.md). Current cross-module status: [AI_FINAL_INTEGRATION_STATUS.md](AI_FINAL_INTEGRATION_STATUS.md). Machine evidence is in `ml/reports/`; logs/XML/screenshots are in ignored `artifacts/test-results/`. Unavailable metrics are not zero and unrun workflows are not passed.
