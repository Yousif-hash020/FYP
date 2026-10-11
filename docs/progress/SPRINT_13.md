# Sprint 13 ? — Continuous Face Verification and Re-Verification

## Identification

Status: NOT STARTED; planning record only. Start/end: NOT RECORDED. Depends on accepted prior software prerequisites. AI acceptance is a separate track. Authority: [consolidated handover](../specifications/NEUROPROCTOR_AUTHORITATIVE_HANDOVER.md), Part4.

## Original requirements and acceptance

**Objective:** Identity checks during authorized live attempts with calibrated uncertainty.

**Implement:** Pre-exam and policy-cadence checks, event/reconnect/reverification triggers, secure reference retrieval, separate tracking from identity claims, face-quality gate, calibrated thresholds and outcomes `MATCH`, `NON_MATCH`, `UNCERTAIN`, `NO_FACE`, `MULTIPLE_FACES`, `MODEL_NOT_CONFIGURED`; bounded retries, staff-assisted verification and audit.

**AI track:** Evaluate licensed appropriate embeddings/verification models with subject-disjoint held-out identities. Report TAR at specified FAR, false accept/reject, calibration, lighting/pose/domain slices; guard demographic/condition robustness on appropriately authorized evaluation data.

**Acceptance gate:** Secure contract/integration and negative tests, uncertain/fallback handling, reference isolation, realistic model verification. If model not evaluated, software may be `SOFTWARE_VERIFIED / AI_CONTRACT_ONLY`, not real identity verification approved.

## Features and architecture

No implementation accepted for this scope in this checkout. Preserve the existing UI, modular API, forced tenant RLS, server session/CSRF and private SFU boundaries. Source/endpoints/tables/migrations for this stage: NOT IMPLEMENTED. Prior source is in [reconciliation](SPRINT_RECONCILIATION_MATRIX.md).

## Technologies and implementation details

No sprint-specific package installed or version chosen. Future components and version/access questions: [dependency inventory](DEPENDENCY_AND_SOFTWARE_REQUIREMENTS.md). Pin and justify actual selections when implemented. No model/data acquisition or metric is recorded.

## Tests, challenges and outcome

Sprint-specific tests: NONE. Acceptance: NOT ACCEPTED. Current prerequisite verification is recorded separately in [health audit](COMPLETED_SPRINTS_HEALTH_AUDIT.md). Dependency, native human or institution checks cannot be passed by mocks. This planning record does not complete a sprint.

## Academic notes

Use this approved scope for requirements/design; implementation/results must cite future actual code, exact versions and real test/evaluation evidence. No start/end dates or results are invented.
