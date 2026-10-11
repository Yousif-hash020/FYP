# Sprint 15 ? — Person, Mobile Phone, Objects, Tracking and Pose Observation

## Identification

Status: NOT STARTED; planning record only. Start/end: NOT RECORDED. Depends on accepted prior software prerequisites. AI acceptance is a separate track. Authority: [consolidated handover](../specifications/NEUROPROCTOR_AUTHORITATIVE_HANDOVER.md), Part4.

## Original requirements and acceptance

**Objective:** Reliable modular proctoring observations on webcam-style videos.

**Implement:** Person and second-person detection, mobile-phone detection, policy-defined objects, frame timestamping, tracking identities, head pose and appropriate person/hand/phone association, bounded inference, CPU/GPU fallback and model registry integration. Use independent per-task models when appropriate, rather than forcing one architecture. Report uncertainty/unknown ownership and never imply phone ownership without evidence.

**New AI training:** New clean, licensed, annotated image datasets with clear and realistic low-resolution webcam images, small/occluded phones, desk/hand positions, hard negatives (cups, books, packets, calculators, paper). Perform duplicate/source/frame isolation, label audit, realistic augmentation, training, early stopping, controlled tuning and independent tests including real annotated webcam-style videos. Use suitable small pretrained architectures feasible on **4 GB dedicated VRAM**; no old Kaggle artifacts.

**Acceptance:** Pre-register >=90% applicable image-level accuracy, box precision, box recall and box F1 targets; also independently report AP50/AP75/mAP50:95, small-object AP, per-class performance, video event F1, false alerts per hour and inference latency; task-specific tracking IDF1/identity switches/pose error. Meet all predeclared applicable quality gates before `AI_MODEL_ACCEPTED`. A `SOFTWARE_VERIFIED` contract-only sprint may be documented while models remain rejected/experimental; never claim the detection feature works with real weights unless verified.

## Features and architecture

No implementation accepted for this scope in this checkout. Preserve the existing UI, modular API, forced tenant RLS, server session/CSRF and private SFU boundaries. Source/endpoints/tables/migrations for this stage: NOT IMPLEMENTED. Prior source is in [reconciliation](SPRINT_RECONCILIATION_MATRIX.md).

## Technologies and implementation details

No sprint-specific package installed or version chosen. Future components and version/access questions: [dependency inventory](DEPENDENCY_AND_SOFTWARE_REQUIREMENTS.md). Pin and justify actual selections when implemented. No model/data acquisition or metric is recorded.

## Tests, challenges and outcome

Sprint-specific tests: NONE. Acceptance: NOT ACCEPTED. Current prerequisite verification is recorded separately in [health audit](COMPLETED_SPRINTS_HEALTH_AUDIT.md). Dependency, native human or institution checks cannot be passed by mocks. This planning record does not complete a sprint.

## Academic notes

Use this approved scope for requirements/design; implementation/results must cite future actual code, exact versions and real test/evaluation evidence. No start/end dates or results are invented.
