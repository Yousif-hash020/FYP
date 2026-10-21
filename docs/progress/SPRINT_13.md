# Sprint 13 - Continuous Face Verification and Re-Verification

## Identification

Status: IN PROGRESS; initial private contract core verified on f8de2ba, 2026-10-21. Full Sprint 13/model acceptance remains false. Sprint 12 consent/reference/assisted software has focused verification; actual biometric/model prerequisites remain open. Later user instructions permit focused software progression. Authority: [consolidated handover](../specifications/NEUROPROCTOR_AUTHORITATIVE_HANDOVER.md), Part4.

## Original requirements and acceptance

**Objective:** Identity checks during authorized live attempts with calibrated uncertainty.

**Implement:** Pre-exam and policy-cadence checks, event/reconnect/reverification triggers, secure reference retrieval, separate tracking from identity claims, face-quality gate, calibrated thresholds and outcomes `MATCH`, `NON_MATCH`, `UNCERTAIN`, `NO_FACE`, `MULTIPLE_FACES`, `MODEL_NOT_CONFIGURED`; bounded retries, staff-assisted verification and audit.

**AI track:** Evaluate licensed appropriate embeddings/verification models with subject-disjoint held-out identities. Report TAR at specified FAR, false accept/reject, calibration, lighting/pose/domain slices; guard demographic/condition robustness on appropriately authorized evaluation data.

**Acceptance gate:** Secure contract/integration and negative tests, uncertain/fallback handling, reference isolation, realistic model verification. If model not evaluated, software may be `SOFTWARE_VERIFIED / AI_CONTRACT_ONLY`, not real identity verification approved.

## Features and architecture

`modules/verification` now contains immutable metadata contracts, a deterministic scheduling reducer and an unmounted orchestration service. Scope binds tenant, student, attempt, exam policy, verification notice/policy, device lease and exact enrollment/reference/model revisions. All timestamps require aware server time and normalize to UTC. Defaults are disabled/unavailable; no public image/vector/score/outcome ingress exists.

The pure reducer covers pre-exam, cadence, genuine reconnect generations and staff-request IDs. It enforces cooldown, at most three attempts per trigger, duplicate suppression and a maximum of 64 receipts. Capacity denies further scheduling without evicting old receipts. Terminal attempts stop dispatch; assisted fallback remains available. State is private in-memory metadata, not durable or cross-process enforcement. No timer, database migration, background worker or attempt-state mutation is installed.

Required scope/reference/runtime ports have unavailable defaults. Missing model/runtime returns explicit score-free NOT_ANALYZED without reference work. Deadline timeouts and fresh clocks gate each sensitive stage. Exact bindings, current authority/basis expiry and post-processing scope/policy/reference/model changes deny results. The foundation processor can only return NOT_ANALYZED/VERIFICATION_NOT_IMPLEMENTED; it cannot return a synthetic MATCH or identity score. No reference bytes are decrypted or frames acquired.

Current camera/recording permissions do not authorize biometric verification. Actual exam biometric cadence/calibration policy, concrete attempt/enrollment/registry owning adapters, durable scheduling/audit and genuine frame/reference processing remain open. Existing owner-session enrollment access must not be bypassed by fabricating a student session. See [ADR 013](../adr/013-private-verification-contracts-and-bounded-scheduling.md).

## Technologies and implementation details

Uses existing pinned Python/Pydantic and standard-library asyncio/UUID/time support. No new dependency, framework, data or model was acquired; no model metric is recorded. Future compatible runtime/data questions remain in the [dependency inventory](DEPENDENCY_AND_SOFTWARE_REQUIREMENTS.md).

## Tests, challenges and outcome

Five focused synthetic private-core cases pass in 0.66 seconds with zero failures/errors/skips. They cover strict immutable metadata/time/bounds and inability to assert match results; missing model/runtime without reference calls; wrong tenant/student/attempt/policy/lease/reference bindings; cadence, reconnect/staff duplicate suppression, cooldown/retry/history limits, terminal state and clock reversal; reference expiry, withdrawal/revocation during work, changed model/policy, sanitized private failures and actual asynchronous timeout.

Independent code review found that a scope/basis could expire during runtime admission before reference metadata lookup. The final gate rechecks fresh authority/basis immediately before that lookup; the regression verifies zero reference reads and processor calls. Earlier test reports remain archived. Ruff/format, strict Mypy for six package/test files and scoped Bandit pass with zero findings/errors. [Evidence](evidence/SPRINT_13.json) records the exact source and hashed local archive. This is initial software-core verification, not real identity verification, SQL integration, model evaluation, comprehensive accessibility or complete Sprint 13 acceptance.

## Academic notes

The initial software result is reproducible using synthetic metadata and the evidence above. Real TAR/FAR/FRR, calibration, subject-disjoint held-out identities and lighting/pose/domain robustness remain NOT EVALUATED. No automatic sanction or academic decision is implemented. Next: approved biometric policy and actual owning adapters with durable scheduling/audit, while preserving missing-model outcomes until accepted models exist.
