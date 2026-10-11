# Sprint 14 ? — Presentation Attack Detection and Media Integrity

## Identification

Status: NOT STARTED; planning record only. Start/end: NOT RECORDED. Depends on accepted prior software prerequisites. AI acceptance is a separate track. Authority: [consolidated handover](../specifications/NEUROPROCTOR_AUTHORITATIVE_HANDOVER.md), Part4.

## Original requirements and acceptance

**Objective:** Evaluate face spoof/replay/photo risks without overclaiming liveness.

**Implement:** Modular PAD adapter, policy-appropriate challenge if justified, media/track/device anomaly signals with explicit caveats, uncertainty, confidence and human fallback, protected sensitive data, resource caps, approved attack scenario harness.

**AI track:** Approved genuine/print/screen replay datasets and real attack trials; measure APCER/BPCER/ACER, attack coverage, lighting/camera effects and error costs. Synthetic-only tests insufficient. Webcam source authenticity, virtual-camera injection and deepfakes cannot be categorically prevented by browser/PAD alone.

**Acceptance gate:** Permission/privacy/contract tests, uncertainty and absent-model modes, independently evaluated PAD gates and accessibility fallbacks. No automated identity sanctions.

## Features and architecture

No implementation accepted for this scope in this checkout. Preserve the existing UI, modular API, forced tenant RLS, server session/CSRF and private SFU boundaries. Source/endpoints/tables/migrations for this stage: NOT IMPLEMENTED. Prior source is in [reconciliation](SPRINT_RECONCILIATION_MATRIX.md).

## Technologies and implementation details

No sprint-specific package installed or version chosen. Future components and version/access questions: [dependency inventory](DEPENDENCY_AND_SOFTWARE_REQUIREMENTS.md). Pin and justify actual selections when implemented. No model/data acquisition or metric is recorded.

## Tests, challenges and outcome

Sprint-specific tests: NONE. Acceptance: NOT ACCEPTED. Current prerequisite verification is recorded separately in [health audit](COMPLETED_SPRINTS_HEALTH_AUDIT.md). Dependency, native human or institution checks cannot be passed by mocks. This planning record does not complete a sprint.

## Academic notes

Use this approved scope for requirements/design; implementation/results must cite future actual code, exact versions and real test/evaluation evidence. No start/end dates or results are invented.
