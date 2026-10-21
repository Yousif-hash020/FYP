# Fresh AI integration plan

Current software checkpoint (2026-10-21): registry/training metadata foundations, consent/reference/assisted software and the initial private verification core have focused verification. All real model/data/framework acquisition, executable training and independent biometric evaluation remain open. The work-package table below is the retained AI plan; software contracts do not satisfy its model metrics.

Planning only, 2026-10-11. No old Kaggle dataset/checkpoint is available. No new data/weights were downloaded, no model trained, no model accepted. Authority: consolidated handover Parts 7–11; preserve original software sprint numbers.

| Work package | Owning software sprint(s) | Dependencies and output | Acceptance evidence |
| --- | --- | --- | --- |
| AI-WP01 Environment/GPU | 11 | Isolated compatible Python/PyTorch, 4 GiB VRAM limits; CPU fallback | Actual CUDA allocation, bounded smoke, versions/memory/latency |
| AI-WP02 Dataset acquisition/processing | 11, task owners 12–15 | Provenance/license manifests; annotation/schema validation; consent where required; split manifests | Duplicates/source/person/video/session isolation, independent annotation audit |
| AI-WP03 Phone detection | 15 | New boxed positives and hard negatives; small detector training | Presence accuracy and box P/R/F1 ≥90% where predefined; AP and small-object metrics; video false alarms |
| AI-WP04 Person/prohibited objects | 15 | Explicit policy class list, separately labelled data | Per-class detection metrics and difficult negatives |
| AI-WP05 Face/landmarks | 12–14 | Licensed detection/landmark data, bounded quality/uncertainty interface | Occlusion/lighting/pose quality and domain evaluation |
| AI-WP06 Face verification | 13 | Enrolment/consent 12; subject-disjoint face trials | FAR/FRR, TAR at declared FAR, ROC/DET and condition analysis |
| AI-WP07 Presentation-attack detection | 14 | Proper licensed PAD protocols; print/replay threat coverage | APCER/BPCER/ACER, attack-specific failures; no universal deepfake claim |
| AI-WP08 Tracking/pose | 15–16 | Person associations and PTS, identity/pose annotation | IDF1/ID switches, pose error, occlusion/temporal consistency |
| AI-WP09 Training automation/tuning | 11, 13–15 | Immutable configs, seeds, resume, train-only augmentation; validation-only bounded search | Logs for every experiment; early stop, VRAM and time budget; no holdout tuning |
| AI-WP10 Registry/export | 11, task owners | Safe ONNX/safetensors provenance, hashes, model/task version and rollback | Quarantine, unsafe pickle rejection, load/export equivalence and promotion gates |
| AI-WP11 Secure backend integration | 11, 13–17 | Authenticated tenant/task jobs, bounded queues/timeouts and explicit unavailable states | Cross-tenant negatives, exhaustion/revocation, CPU/GPU measurements |
| AI-WP12 Live/video incident evaluation | 16–19, 24–25 | 08 capture, PTS-aligned observations, deterministic rules and authorized evidence | Event P/R/F1, false alerts/hour, missed events and latency on independently labelled videos |

## New dataset candidates, not authorized downloads

| Candidate / primary source | Task and annotation fit | Limits/access/license gate |
| --- | --- | --- |
| [Open Images V7](https://storage.googleapis.com/openimages/web/factsfigures_v7.html) | Person/phone/object bounding boxes; selected positive/negative subset | Entire corpus unsuitable for this laptop. Annotation CC BY 4.0; individual image license/provenance must be checked. Webcam negatives and video annotation still needed |
| [COCO detection](https://cocodataset.org/dataset/detection-2017.htm) | Person/cell-phone boxes, difficult object context | Verify individual image rights and annotation terms, subset sizes/class balance before acquisition; no assumed webcam representativeness |
| [WIDER FACE paper](https://arxiv.org/abs/1511.06523) | Face boxes across scale/occlusion | Official data/license access must be verified; not identity verification labels |
| [WFLW official project](https://github.com/wywu/LAB) | 98 landmarks, 7,500/2,500 split | Verify dataset rights and suitability; do not substitute landmarks for identity |
| [Replay-Attack owner record](https://zenodo.org/records/4593128) | 1,300 clips, 50 subjects, 320×240/25fps; print/replay, native protocol | Noncommercial research EULA/signatory and professional email/access approval; BLOCKED until granted; do not follow unrelated voice-attack link |
| [OULU-NPU official site](https://sites.google.com/site/oulunpudatabase/) | 4,950 videos, 55 subjects, mobile print/replay conditions | Research access/EULA and institutional email; BLOCKED until approved; mobile domain differs from webcam |
| [MOT17 official benchmark](https://motchallenge.net/data/MOT17/) | Tracking identities/boxes | Street footage domain gap; detector variants reuse frames and must not cross splits; rights and bounded subset pending |
| New consented exam-style video collection | Phones/books/multiple persons and benign gaze, fidgeting, poor light, occlusion, outages/accessibility | Proposal only. Institutional authorization, consent, privacy/access/retention, independent annotators and collection budget required |

BIWI access/metadata could not be verified; it is not an approved dependency. No generic detector/tracker dataset alone validates proctoring event semantics. Retain low-resolution, distant/partially occluded phone positives and similar-object/book/calculator/bottle negatives; do not remove difficult examples to inflate metrics.

## Bounded 4 GiB experiment design

At Sprint 11, verify a compatible GPU build and separately licensed initialization weights. Begin with a small smoke subset, batch 1–2, approximately 320–416 input for a small detector, one GPU process; adjust only after memory measurement. Use gradient accumulation/checkpointing where justified, measured mixed precision support, deterministic seed/config capture, resume and early stopping. No exact training-time promise before smoke. Estimate raw/processed/cache/checkpoint storage separately with free-space reserve; obtain permission for substantial datasets/weights and long runs.

Freeze source/person/video/session-disjoint splits, including near-duplicate checks, before tuning. Augment train only; tune on validation; seal independently annotated webcam-style holdout. Register all failed runs. Predeclare applicable ≥90% accuracy/P/R/F1, detection IoUs/confidence plus AP50/AP75/mAP/small-object AP, FAR/FRR/TAR, APCER/BPCER/ACER, tracking/pose gates and video false-alert/latency limits. No task passes by substituting easier image presence metrics for localization or by repeatedly tuning the final holdout. Report subgroup/condition limits without claiming guilt or production safety.

Sprint 21 begins with an evidence-cited deterministic CPU/$0 baseline, scoped to authorized attempt facts. Optional learned language model requires its own rights, budget, evaluation and unsupported-question refusal. No automatic grades or sanctions.
