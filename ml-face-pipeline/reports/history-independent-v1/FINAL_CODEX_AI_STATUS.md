# Independent facial AI phase status

Actual machine: ASUS TUF Gaming F15 FX506LI, i5-10300H, ~32 GiB RAM, GTX 1650 Ti 4 GiB, driver 617.42, torch 2.9.1+cu126. Neural weights were not trained or modified. All application flags remain unchanged.

| Module | Independent evidence | Result | Disposition |
| --- | --- | --- | --- |
| Face, general WIDER subset | 196 images / 1,635 valid faces | F1 68.31%, AP50 59.00% | Below 80% |
| Face, predeclared controlled subset | 49 images / one sufficiently large clear face each | P 95.83%, R 93.88%, F1 94.85% | Scoped accuracy screen met; no automatic enablement |
| Native 68 landmarks | 507 COFW tests | NME 11.36%; failure 43.39% | Below declared screen |
| Head pose | 460 held-out probes / 5 people, references excluded | Macro F1 41.39% | Below 80% |
| Eye heuristic vs camera gaze proxy | 120 held-out images / 4 people | Macro F1 5.33%; UNKNOWN 67.50% | Diagnostic only; anatomical pupil accuracy unmeasured |
| SFace verification | 449 genuine / 1796 impostor scored pairs | TAR 99.11%; FAR 5.57%; empirical EER 1.11% | Fails declared 1% FAR screen |
| PAD | Actual CPU/CUDA inference only | APCER/BPCER/ACER unmeasured | Disabled, unqualified |

95 tests pass (original83 plus12 new cases), actual independent image metrics and video/resource evidence are complete, and the updated wheel is built/installed in an owned target. A scoped face accuracy screen passes; no fully qualified examination model or automatic biometric/misconduct decision is enabled. No neural training occurred. Review [independent validation](independent-v1/INDEPENDENT_VALIDATION.md), [failure analysis](independent-v1/FAILURE_ANALYSIS.md), [inventory](independent-v1/qualified-model-inventory.json), [remaining blockers](independent-v1/REMAINING_BLOCKERS.md) and the canonical handoff. Previous narratives are retained under reports/phase1; they no longer describe current artifact availability.
