# Sprint 21 ? — Evidence-Grounded AI Session Intelligence and Q&A

## Identification

Status: NOT STARTED; planning record only. Start/end: NOT RECORDED. Depends on accepted prior software prerequisites. AI acceptance is a separate track. Authority: [consolidated handover](../specifications/NEUROPROCTOR_AUTHORITATIVE_HANDOVER.md), Part4.

## Original requirements and acceptance

**Objective:** Provide individual per-attempt session overviews grounded only in actual authorized records.

**Implement:** Per-student session summary with time in exam, connectivity, verification checks, evidence gaps, observed vs reviewed incident counts, timestamped sections, provenance, privacy-safe caching and invalidation, `GENERATE / REGENERATE`, audit and ACL. Evidence-grounded question answering must cite available source facts, reject unsupported requests and respect tenant/student permissions. A deterministic **templated summary** is required as a $0 CPU baseline; distinguish template text from actual LLM/VLM generation. Optional models only if affordable/validated and supported by representative data.

**Acceptance gate:** No hallucinated observations, correct summary arithmetic, evidence links/timecodes, controlled visibility, timeout/caching/invalidation, model-absent fallbacks and user review of uncertain findings.

## Features and architecture

No implementation accepted for this scope in this checkout. Preserve the existing UI, modular API, forced tenant RLS, server session/CSRF and private SFU boundaries. Source/endpoints/tables/migrations for this stage: NOT IMPLEMENTED. Prior source is in [reconciliation](SPRINT_RECONCILIATION_MATRIX.md).

## Technologies and implementation details

No sprint-specific package installed or version chosen. Future components and version/access questions: [dependency inventory](DEPENDENCY_AND_SOFTWARE_REQUIREMENTS.md). Pin and justify actual selections when implemented. No model/data acquisition or metric is recorded.

## Tests, challenges and outcome

Sprint-specific tests: NONE. Acceptance: NOT ACCEPTED. Current prerequisite verification is recorded separately in [health audit](COMPLETED_SPRINTS_HEALTH_AUDIT.md). Dependency, native human or institution checks cannot be passed by mocks. This planning record does not complete a sprint.

## Academic notes

Use this approved scope for requirements/design; implementation/results must cite future actual code, exact versions and real test/evaluation evidence. No start/end dates or results are invented.
