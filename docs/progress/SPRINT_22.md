# Sprint 22 ? — University SIS/LMS Adapters and Integration

## Identification

Status: NOT STARTED; planning record only. Start/end: NOT RECORDED. Depends on accepted prior software prerequisites. AI acceptance is a separate track. Authority: [consolidated handover](../specifications/NEUROPROCTOR_AUTHORITATIVE_HANDOVER.md), Part4.

## Original requirements and acceptance

**Objective:** Controlled external university integration with minimal privilege.

**Implement:** Adapter contracts for roster/schedule/enrollment sync, appropriately approved standards (evaluate LTI 1.3, Moodle, Canvas only if institution supports), signed webhooks/OAuth as appropriate, mapping and conflict reconciliation, bounded retry/outage handling, rollback, audit and manual override. No unintended grade submission or uncontrolled transfer of student records.

**Acceptance gate:** Local fake/sandbox provider contract tests, idempotency and replay protection, tenant mapping, outage recovery and failure isolation. Actual university rollout remains BLOCKED until real institution credentials/approval exist.

## Features and architecture

No implementation accepted for this scope in this checkout. Preserve the existing UI, modular API, forced tenant RLS, server session/CSRF and private SFU boundaries. Source/endpoints/tables/migrations for this stage: NOT IMPLEMENTED. Prior source is in [reconciliation](SPRINT_RECONCILIATION_MATRIX.md).

## Technologies and implementation details

No sprint-specific package installed or version chosen. Future components and version/access questions: [dependency inventory](DEPENDENCY_AND_SOFTWARE_REQUIREMENTS.md). Pin and justify actual selections when implemented. No model/data acquisition or metric is recorded.

## Tests, challenges and outcome

Sprint-specific tests: NONE. Acceptance: NOT ACCEPTED. Current prerequisite verification is recorded separately in [health audit](COMPLETED_SPRINTS_HEALTH_AUDIT.md). Dependency, native human or institution checks cannot be passed by mocks. This planning record does not complete a sprint.

## Academic notes

Use this approved scope for requirements/design; implementation/results must cite future actual code, exact versions and real test/evaluation evidence. No start/end dates or results are invented.
