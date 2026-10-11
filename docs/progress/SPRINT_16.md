# Sprint 16 ? — Temporal Behavior / Versioned Monitoring Rules

## Identification

Status: NOT STARTED; planning record only. Start/end: NOT RECORDED. Depends on accepted prior software prerequisites. AI acceptance is a separate track. Authority: [consolidated handover](../specifications/NEUROPROCTOR_AUTHORITATIVE_HANDOVER.md), Part4.

## Original requirements and acceptance

**Objective:** Turn uncertain observations into explainable policy-specific review signals.

**Implement:** Versioned declarative exam rules, multi-frame confirmation, time windows, repeated-person/possible-phone/identity/authorized stream interruption observations, confidence/calibration and cooldown, dedupe, chronology correction for dropped/duplicated/out-of-order frames, policy-scoped thresholds and evidence references. Avoid construing normal gaze, disability-related movements or brief connectivity loss as misconduct.

**Acceptance gate:** Deterministic temporal scenarios and real-world negative cases, policy versioning, false-alert rate, missing frame/PTS tests and explainability. No autonomous cheating determination.

## Features and architecture

No implementation accepted for this scope in this checkout. Preserve the existing UI, modular API, forced tenant RLS, server session/CSRF and private SFU boundaries. Source/endpoints/tables/migrations for this stage: NOT IMPLEMENTED. Prior source is in [reconciliation](SPRINT_RECONCILIATION_MATRIX.md).

## Technologies and implementation details

No sprint-specific package installed or version chosen. Future components and version/access questions: [dependency inventory](DEPENDENCY_AND_SOFTWARE_REQUIREMENTS.md). Pin and justify actual selections when implemented. No model/data acquisition or metric is recorded.

## Tests, challenges and outcome

Sprint-specific tests: NONE. Acceptance: NOT ACCEPTED. Current prerequisite verification is recorded separately in [health audit](COMPLETED_SPRINTS_HEALTH_AUDIT.md). Dependency, native human or institution checks cannot be passed by mocks. This planning record does not complete a sprint.

## Academic notes

Use this approved scope for requirements/design; implementation/results must cite future actual code, exact versions and real test/evaluation evidence. No start/end dates or results are invented.
