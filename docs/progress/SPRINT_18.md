# Sprint 18 ? — Real-Time Assigned-Invigilator Alerts

## Identification

Status: NOT STARTED; planning record only. Start/end: NOT RECORDED. Depends on accepted prior software prerequisites. AI acceptance is a separate track. Authority: [consolidated handover](../specifications/NEUROPROCTOR_AUTHORITATIVE_HANDOVER.md), Part4.

## Original requirements and acceptance

**Objective:** Secure, durable and recoverable alert delivery.

**Implement:** Per-assignment authenticated SSE/WebSocket or equivalent delivery, severity and context, acknowledgement, durable history, replay/reconnect catch-up, idempotent retries, deduplication, cooldown/rate limits, queue bounds/backpressure and event audit. No public/global broadcast of alerts.

**Acceptance gate:** Cross-exam and cross-tenant delivery denial, forced-removal behavior, reconnect replay, durable ack, duplicate storms, measured latency at documented load and privacy checks.

## Features and architecture

No implementation accepted for this scope in this checkout. Preserve the existing UI, modular API, forced tenant RLS, server session/CSRF and private SFU boundaries. Source/endpoints/tables/migrations for this stage: NOT IMPLEMENTED. Prior source is in [reconciliation](SPRINT_RECONCILIATION_MATRIX.md).

## Technologies and implementation details

No sprint-specific package installed or version chosen. Future components and version/access questions: [dependency inventory](DEPENDENCY_AND_SOFTWARE_REQUIREMENTS.md). Pin and justify actual selections when implemented. No model/data acquisition or metric is recorded.

## Tests, challenges and outcome

Sprint-specific tests: NONE. Acceptance: NOT ACCEPTED. Current prerequisite verification is recorded separately in [health audit](COMPLETED_SPRINTS_HEALTH_AUDIT.md). Dependency, native human or institution checks cannot be passed by mocks. This planning record does not complete a sprint.

## Academic notes

Use this approved scope for requirements/design; implementation/results must cite future actual code, exact versions and real test/evaluation evidence. No start/end dates or results are invented.
