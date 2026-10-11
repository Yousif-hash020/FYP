# Sprint 12 ? — Secure Biometric Enrollment, Consent and Alternatives

## Identification

Status: NOT STARTED; planning record only. Start/end: NOT RECORDED. Depends on accepted prior software prerequisites. AI acceptance is a separate track. Authority: [consolidated handover](../specifications/NEUROPROCTOR_AUTHORITATIVE_HANDOVER.md), Part4.

## Original requirements and acceptance

**Objective:** Establish protected quality-checked student identity reference enrollment.

**Implement:** Explicit approved processing basis/notice, authorized identity capture, face/landmark and quality assessment (lighting, occlusion, blur, multiple faces), encrypted minimal embeddings/templates, strict key/access controls, reference version/expiry/revocation/deletion, per-tenant and per-student isolation, audit, consent withdrawal handling as required, assisted non-biometric fallback and accessible UX. No raw biometric capture without institutional/participant authorization.

**AI track:** Evaluate appropriate licensed face detection/quality models and independently test localization and robustness. Synthetic mock flows only prove contracts, not biometric correctness.

**Acceptance gate:** Unauthorized/invalid/low-quality enrollment denial, encryption and template isolation, cleanup and withdrawal, supervised alternatives, audit, accessibility, quality evaluation and documented external approval blockers.

## Features and architecture

No implementation accepted for this scope in this checkout. Preserve the existing UI, modular API, forced tenant RLS, server session/CSRF and private SFU boundaries. Source/endpoints/tables/migrations for this stage: NOT IMPLEMENTED. Prior source is in [reconciliation](SPRINT_RECONCILIATION_MATRIX.md).

## Technologies and implementation details

No sprint-specific package installed or version chosen. Future components and version/access questions: [dependency inventory](DEPENDENCY_AND_SOFTWARE_REQUIREMENTS.md). Pin and justify actual selections when implemented. No model/data acquisition or metric is recorded.

## Tests, challenges and outcome

Sprint-specific tests: NONE. Acceptance: NOT ACCEPTED. Current prerequisite verification is recorded separately in [health audit](COMPLETED_SPRINTS_HEALTH_AUDIT.md). Dependency, native human or institution checks cannot be passed by mocks. This planning record does not complete a sprint.

## Academic notes

Use this approved scope for requirements/design; implementation/results must cite future actual code, exact versions and real test/evaluation evidence. No start/end dates or results are invented.
