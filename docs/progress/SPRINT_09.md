# Sprint 09 ? — Invigilator Live Monitoring Console

## Identification

Status: NOT STARTED; planning record only. Start/end: NOT RECORDED. Depends on accepted prior software prerequisites. AI acceptance is a separate track. Authority: [consolidated handover](../specifications/NEUROPROCTOR_AUTHORITATIVE_HANDOVER.md), Part4.

## Original requirements and acceptance

**Objective:** Secure live monitoring for only assigned invigilators.

**Implement:** Authorized multi-stream live grid, responsive existing-style UI, student/session search and filtering, full-screen viewer, participant/camera/screen-share state, connection/media QoS, bandwidth-aware subscription, disconnected/reconnecting badges, session-specific secure communication/reverification request where policies allow, token/session expiry behavior and forced subscription removal on assignment revocation.

**Security:** Enforce permissions at server-side assignment and LiveKit grant/subscription layers. Never cross-tenant, cross-exam or global stream broadcast; preserve existing WebRTC/SFU architecture.

**Acceptance gate:** Authorized assigned viewer works; unassigned/revoked viewer denied and removed; cross-tenant isolation; low-bandwidth/quality changes; reconnect; UI accessibility and desktop/mobile; real local SFU smoke using synthetic media. Document actual tests, failures, files and screenshots.

## Features and architecture

No implementation accepted for this scope in this checkout. Preserve the existing UI, modular API, forced tenant RLS, server session/CSRF and private SFU boundaries. Source/endpoints/tables/migrations for this stage: NOT IMPLEMENTED. Prior source is in [reconciliation](SPRINT_RECONCILIATION_MATRIX.md).

## Technologies and implementation details

No sprint-specific package installed or version chosen. Future components and version/access questions: [dependency inventory](DEPENDENCY_AND_SOFTWARE_REQUIREMENTS.md). Pin and justify actual selections when implemented. No model/data acquisition or metric is recorded.

## Tests, challenges and outcome

Sprint-specific tests: NONE. Acceptance: NOT ACCEPTED. Current prerequisite verification is recorded separately in [health audit](COMPLETED_SPRINTS_HEALTH_AUDIT.md). Dependency, native human or institution checks cannot be passed by mocks. This planning record does not complete a sprint.

## Academic notes

Use this approved scope for requirements/design; implementation/results must cite future actual code, exact versions and real test/evaluation evidence. No start/end dates or results are invented.
