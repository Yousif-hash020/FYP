# Sprint 13 - Continuous Face Verification and Re-Verification

## Identification

Status: IN PROGRESS; owning metadata API and durable scheduling slice verified on bcb7a52, 2026-10-21. The initial private core on f8de2ba is preserved separately. Full Sprint 13/model acceptance remains false. Sprint 12 consent/reference/assisted software has focused verification; actual biometric/model prerequisites remain open. Later user instructions permit focused software progression. Authority: [consolidated handover](../specifications/NEUROPROCTOR_AUTHORITATIVE_HANDOVER.md), Part4.

## Original requirements and acceptance

**Objective:** Identity checks during authorized live attempts with calibrated uncertainty.

**Implement:** Pre-exam and policy-cadence checks, event/reconnect/reverification triggers, secure reference retrieval, separate tracking from identity claims, face-quality gate, calibrated thresholds and outcomes `MATCH`, `NON_MATCH`, `UNCERTAIN`, `NO_FACE`, `MULTIPLE_FACES`, `MODEL_NOT_CONFIGURED`; bounded retries, staff-assisted verification and audit.

**AI track:** Evaluate licensed appropriate embeddings/verification models with subject-disjoint held-out identities. Report TAR at specified FAR, false accept/reject, calibration, lighting/pose/domain slices; guard demographic/condition robustness on appropriately authorized evaluation data.

**Acceptance gate:** Secure contract/integration and negative tests, uncertain/fallback handling, reference isolation, realistic model verification. If model not evaluated, software may be `SOFTWARE_VERIFIED / AI_CONTRACT_ONLY`, not real identity verification approved.

## Features and architecture

`modules/verification` contains immutable metadata contracts, a deterministic scheduling reducer and private orchestration. The mounted API handles own-attempt notices, choices and scheduling metadata only. Scope binds tenant, student, attempt, exam policy, verification notice/policy, device lease, verification-choice generation and enrollment/reference/model revisions. All timestamps require aware server time and normalize to UTC. Processing defaults are disabled/unavailable; no public image/vector/score/outcome ingress exists.

The reducer covers pre-exam, cadence, genuine reconnect generations and staff-request IDs. Migration 0013 now persists schedule snapshots, immutable command receipts and immutable check metadata in three forced-RLS tables. Composite foreign keys bind the real attempt/student/exam/tenant; schedule and audit updates commit atomically under the tenant lock. Optimistic revisions and command replay prevent duplicate mutation. Cooldown and the total 64-dispatch budget survive context/choice resets and application reconstruction. The core allows at most three attempts per trigger; current missing-model outcomes complete without automatic retries. No unattended timer, capture worker or attempt-state mutation is installed.

The metadata API composes actual attempt, directory, enrollment and registry owners. CHECK requires the real owner session/device lease, current roster, current exam acknowledgement and live server window. Triggers use genuine immutable reconnect events and current-policy staff-request IDs; an ACTIVE rejoin retry creates no reconnect. The enrollment port projects reference metadata without selecting encrypted bytes, and the catalog takes an explicit task without fabricated frame IDs. Missing model/runtime returns score-free NOT_ANALYZED without reference work. Runtime availability remains false even for accepted registry metadata. Deadline and fresh-clock gates protect private orchestration; no reference is decrypted, frame acquired, score or synthetic MATCH emitted.

Camera/recording permissions do not authorize biometric verification. Optional exam settings now declare a distinct verification notice/basis/expiry and bounded cadence, disabled by default. A separate exact-notice verification choice and current enrollment consent are required. Existing policy freeze and supervised alternatives remain intact. Natural approval expiry denies processing while leaving historical policy reads valid. Choice withdrawal remains available to an otherwise eligible owner after exam closure; it does not delete the separate enrollment reference. Frontend controls, real private frame/reference processing, accepted calibration/models and operational worker execution remain open. See [ADR 013](../adr/013-private-verification-contracts-and-bounded-scheduling.md) and the [runbook](../runbooks/verification-development.md).

## Technologies and implementation details

Uses existing locked Python/Pydantic/FastAPI/SQLAlchemy/Alembic/PostgreSQL and asyncio/UUID/time support. Generated OpenAPI/TypeScript contracts include the metadata API and optional exam settings. No new dependency, framework, data or model was acquired; no model metric is recorded. Future runtime/data questions remain in the [dependency inventory](DEPENDENCY_AND_SOFTWARE_REQUIREMENTS.md).

## Tests, challenges and outcome

The initial f8de2ba source passed five synthetic private-core cases in 0.66 seconds with zero failures/errors/skips. They cover strict immutable metadata/time/bounds and inability to assert match results; missing model/runtime without reference calls; wrong tenant/student/attempt/policy/lease/reference bindings; cadence, reconnect/staff duplicate suppression, cooldown/retry/history limits, terminal state and clock reversal; reference expiry, withdrawal/revocation during work, changed model/policy, sanitized private failures and actual asynchronous timeout. The current affected rerun is recorded below.

The current slice adds three real PostgreSQL/API cases, passing in 19.27 seconds with zero failures/errors/skips, plus two settings cases passing in 1.33 seconds. Five affected core cases pass in 2.84 seconds. Database checks cover role/tenant/owner/origin/CSRF/notice/lease denial, current enrollment, missing-model dispatch, real staff/reconnect sources, acknowledgement remaining NOT_PERFORMED, command replay, application reconstruction, supervised fallback, session revocation, forced RLS/pool reset, composite foreign keys, immutable history, concurrent stale commands, audit rollback, enrollment withdrawal, policy freeze and exam closure. Migrations 0001-0013 upgraded, downgraded to base and upgraded again.

Review corrected first-insert revision ordering, expiry validation on persisted policy reads, and a deadline boundary before trigger construction. The initial integration fixture wrongly attempted a policy change after the protected exam start; it was corrected to configure the future exam before the synthetic operator moves its window. Failed logs/XML remain retained. Ruff/format, strict Mypy for 16 source/test files, TypeScript, generated contract drift, source boundary, secret scan and scoped Bandit pass. No new frontend runtime code/browser check or production build is claimed. [Evidence](evidence/SPRINT_13.json) records exact source, test scope and the hashed archive. This is focused metadata/scheduling verification, not real identity verification, model evaluation, accessibility or complete Sprint 13 acceptance.

## Academic notes

The software result is reproducible using synthetic metadata and the evidence above. Real TAR/FAR/FRR, calibration, subject-disjoint held-out identities and lighting/pose/domain robustness remain NOT EVALUATED. No automatic sanction or academic decision is implemented. Next: verification notice/editor/participant controls and genuine private frame/reference/model processing, preserving disabled capture and missing-model outcomes until those separate gates are satisfied.
