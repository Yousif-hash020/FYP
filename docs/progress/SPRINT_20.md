# Sprint 20 ? — Access-Controlled Reports and Operational Analytics

## Identification

Status: NOT STARTED; planning record only. Start/end: NOT RECORDED. Depends on accepted prior software prerequisites. AI acceptance is a separate track. Authority: [consolidated handover](../specifications/NEUROPROCTOR_AUTHORITATIVE_HANDOVER.md), Part4.

## Original requirements and acceptance

**Objective:** Accurate institutional reporting that distinguishes AI observations from reviewed outcomes.

**Implement:** Scoped examination/attempt/activity reports, event timelines, human review outcomes, false alarms/connectivity/performance analytics, policy/model versions and uncertainty, secure PDF/CSV exports if required, signed/hash-verifiable report manifests when practical, download expiry/logging, filtering, aggregation and accessibility.

**Acceptance gate:** Tenant/role/report-scope isolation, accurate reconciliation to trusted source records, high-volume export/timeout, no leakage, immutable export audit and no 'confirmed cheating' for unresolved AI flags.

## Features and architecture

No implementation accepted for this scope in this checkout. Preserve the existing UI, modular API, forced tenant RLS, server session/CSRF and private SFU boundaries. Source/endpoints/tables/migrations for this stage: NOT IMPLEMENTED. Prior source is in [reconciliation](SPRINT_RECONCILIATION_MATRIX.md).

## Technologies and implementation details

No sprint-specific package installed or version chosen. Future components and version/access questions: [dependency inventory](DEPENDENCY_AND_SOFTWARE_REQUIREMENTS.md). Pin and justify actual selections when implemented. No model/data acquisition or metric is recorded.

## Tests, challenges and outcome

Sprint-specific tests: NONE. Acceptance: NOT ACCEPTED. Current prerequisite verification is recorded separately in [health audit](COMPLETED_SPRINTS_HEALTH_AUDIT.md). Dependency, native human or institution checks cannot be passed by mocks. This planning record does not complete a sprint.

## Academic notes

Use this approved scope for requirements/design; implementation/results must cite future actual code, exact versions and real test/evaluation evidence. No start/end dates or results are invented.
