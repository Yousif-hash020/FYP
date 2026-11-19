# Facial AI improvement and independent v2 results

Client date: 2026-10-31. Existing pipeline reused; all changes remain in `ml-face-pipeline/`. No neural training, shared application changes or automatic promotion occurred. All 109 tests pass, including the original95. The v1 report tree is byte-for-byte unchanged.

| Component | Measured v2 result | Qualification |
| --- | --- | --- |
| Face detection | F1 **82.29%**, P 83.64%, R 80.98%; 196 fresh images,1667 faces | Point target passed; event95CI 77.68%–86.89% misses predeclared lower-bound gate |
| Native68 landmarks | COFW NME **9.32%**, failure 33.14% | Improved vs same-box dlib; opened benchmark, still below screen |
| Fresh six-point landmarks | NME **3.96%**, 0/90 failures | Six eye/mouth points only; full68 qualification incomplete |
| Head pose | MacroF1 **77.60%**, accuracy 89.49%; 276 probes,3 new people | Below80%; roll/unknown truth absent |
| Camera-gaze direction | Supported-class macroF1 **57.29%**;90 probes,3 new people | Below80%; no UP examples, anatomical pupil truth absent |
| SFace verification | FAR **0.182%**, FRR 0.727%, end-to-end TAR 98.91% | Empirical targets passed; security review required |
| PAD | APCER/BPCER/ACER unmeasured | Disabled |

The face development comparison uses identical72 fresh images: YuNet960/.5/512 scored75.0%; SCRFD960/.3/512 scored84.4%. The final configuration was frozen before opening new final images. Its82.3% final result and the old68.3% result use different cohorts; their difference is not a paired causal estimate. V2 final image IDs all exclude v1 and development event groups. Author pretraining/validation exposure to WIDER cannot be ruled out. New head/gaze subjects exclude all v1 subjects. SFace calibration uses only development people01–06; final people07/09/10 were never used for threshold selection.

The selected face profile is960px/512 outputs; downstream neural experiments use640px/32 outputs. These are distinct configurations. The combined pipeline is not qualified by the detector-only score. All application flags remain off. [Detailed inventory](qualified-model-inventory.json), [failure analysis](FAILURE_ANALYSIS.md), [GPU benchmark](GPU_PERFORMANCE.md), [regressions](regression.log), and [owner handoff](../../handover/CODEX_FACE_PIPELINE_HANDOFF.md).
