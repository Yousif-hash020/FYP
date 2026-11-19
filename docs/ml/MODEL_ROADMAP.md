# Current visual-model workstream

This records Codex-owned ML artifacts as of 2026-10-24. Software modules and
synthetic engineering checks are distinct from trained, accepted models.

| Priority | Model family | Actual ML state | Next dependency |
|---|---|---|---|
| 01 | Phone detection | Seven fine-tuning runs, all experimental; crop inference recovers 7/21 small development objects but raises FP | Better precision with small-object recall; independent image/video corpus |
| 02 | Person/multiple-person detection | 192 train / 64 validation metadata candidates; acquisition code and 128 MiB proposal prepared; no task-specific training | Acquisition authorization, per-image rights and visual review |
| 03 | Face detection/landmarks | No trained artifact in this ML workstream | Licensed data, model/landmark/quality evaluation plan |
| 04 | Face verification | No trained artifact in this ML workstream | Approved enrollment-reference handling, impostor/calibration evaluation |
| 05 | Presentation attack detection | No trained artifact in this ML workstream | Licensed print/replay data, subject/session separation and PAD metrics |
| 06 | Tracking/head pose | No evaluated artifact in this ML workstream | Accepted detector outputs and representative temporal/pose annotations |

Phone work is retained for improvement and independent evaluation, with no more
automatic repeated training on the consumed one-run budgets. Model 02 data work
can proceed while phone acceptance is unresolved. No audio models are in scope.

Latest completed work: [CPU crop experiment](PHONE_TILED_INFERENCE_EXPERIMENT.md)
and [person data preparation](PERSON_DATA_PREPARATION.md). No model is accepted or
ready for production integration. General software sprint ownership remains with
Antigravity; this document does not change sprint completion status.


## Current integration evidence - 2026-10-28

The new prompt expands Codex's shared integration remit while Antigravity is
inactive; experimental detector gate is independent F1 >=0.80 (final target0.90).
Sania YOLO12 phone: actual GPU/CPU functional; reused-development F1 0.393939,
not qualified. Existing COCO SSDLite person: GPU/CPU functional, accuracy unknown.
Person cohort: 256 acquired, 72 visually quarantined, 184 provisional, not admitted.
Dlib landmarks/head/eye: CPU functional diagnostics, no directional qualification.
No new training, final-test inference, registry acceptance or enabled detectors.
See docs/ai/AI_FINAL_INTEGRATION_STATUS.md for implementation and remaining gaps.
