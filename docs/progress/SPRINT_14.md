# Sprint 14 - Presentation Attack Detection and Media Integrity

## Identification

Status: FOCUSED_LOCAL_SOFTWARE_ACCEPTED (AI_CONTRACT_ONLY); initial private PAD metadata foundation verified on c0c682d; owning PostgreSQL forced-RLS metadata integration, video-only evidence guard, and clean module boundaries verified on branch `feature/antigravity-software`, 2026-10-23. Full prior-sprint/model acceptance remains open. Real model training and benchmark evaluations belong to Codex. Authority: [consolidated handover](../specifications/NEUROPROCTOR_AUTHORITATIVE_HANDOVER.md), Part 4.

## Original requirements and acceptance

**Objective:** Evaluate face spoof/replay/photo risks without overclaiming liveness.

**Implement:** Modular PAD adapter, policy-appropriate challenge if justified, media/track/device anomaly signals with explicit caveats, uncertainty, confidence and human fallback, protected sensitive data, resource caps, approved attack scenario harness.

**AI track:** Approved genuine/print/screen replay datasets and real attack trials; measure APCER/BPCER/ACER, attack coverage, lighting/camera effects and error costs. Synthetic-only tests insufficient. Webcam source authenticity, virtual-camera injection and deepfakes cannot be categorically prevented by browser/PAD alone.

**Acceptance gate:** Permission/privacy/contract tests, uncertainty and absent-model modes, independently evaluated PAD gates and accessibility fallbacks. No automated identity sanctions.

## Initial implementation plan and acceptance

Build an unmounted `presentation_attack` package using existing Python/Pydantic/asyncio only. Keep strict immutable UTC metadata, tenant/student/attempt/exam/policy/device-lease bindings, short deadlines and bounded media provenance. Required scope, accepted-model/runtime and trusted-provenance ports have unavailable defaults; no production owning adapter or public ingress is implied. PAD requires its own approved purpose/choice, not camera permission, enrollment reference consent or verification choice.

The initial result contract cannot express liveness, spoof or identity success: `NOT_ANALYZED`, source authenticity `NOT_ATTESTED`, automatic action `NONE`, accessible human fallback. A small reducer may summarize trusted track/source/timestamp discontinuities as uncertain technical observations only. It cannot determine an attack or misconduct. Do not synthesize frame/recording IDs or accept client-selected observations to bypass a missing trusted source. No challenge is justified or enabled in this metadata foundation.

Focused acceptance is five main cases: strict contract/time/bounds and rejected outcome injection; missing model/runtime without private provenance access; wrong/currently revoked scope or absent distinct PAD basis; bounded neutral anomaly metadata from synthetic private owning-port fixtures; deadline/clock/timeout and in-work authorization changes. Run scoped Ruff/format/Mypy/Bandit and retain exact reports. Synthetic fixtures prove contracts only, never attack coverage, APCER/BPCER/ACER or real source authenticity. No dependency, model, dataset or framework download or training is included.

## Owning metadata integration plan - 2026-10-22

Add separate optional PAD exam notice/basis/expiry settings, disabled by default, and own-attempt metadata GET/command endpoints. ALLOW_PAD acknowledges the exact current PAD notice; assistance, decline and explicit withdrawal remain independent of camera, enrollment and verification choices. CHECK requires actual current student/directory/roster/session, camera-authorized standard READY/ACTIVE attempt, acknowledgement and held device lease. Otherwise eligible owners may still withdraw after closure. Public input contains only command/revision/notice or device-lease fields; diagnostic/provenance/model/outcome fields are rejected.

Persist choices, immutable commands and immutable check metadata in three forced-RLS tables with composite attempt/student/exam/tenant keys, optimistic revisions, replay protection and atomic resource audit. Bound total checks to 64, CHECK cooldown to five seconds, normal commands to 254 with two reserved decline/withdraw commands, and public recent checks to five. No scheduler, capture, model execution or automatic academic action is enabled. Current accepted PAD model selection must reuse actual signed registry gates and retain runtime_available=false; no approval expiry is invented. Any catalog freshness deadline is explicitly snapshot validity, distinct from optional actual model expiry.

Use real owning adapters. Only genuine trusted server media observations can support a future provenance descriptor; SFU grant intent, camera permission or caller telemetry must not be converted into fabricated source/track observations. If that trusted producer is absent, keep provenance unavailable and document the gap. Focused acceptance is three disposable PostgreSQL/API cases covering exact notice/positive metadata, role/tenant/lease/CSRF/input denials, replay/concurrency/RLS/audit rollback/withdrawal/closure; affected core and policy cases plus scoped static/security/contracts only. No repeated full baseline or manual testing.

## Features and architecture

The unmounted `modules/presentation_attack` package implements strict private metadata contracts, unavailable owning ports and bounded orchestration. Camera-only binding covers tenant/student/attempt/exam/policy/device lease and a separate PAD notice/choice epoch. Current purpose/basis/choice, accepted PAD model/runtime and trusted provenance are required. Missing model/runtime returns before provenance access. Wall/monotonic clocks, ten-second timeout, before-access admission and post-work scope/model/provenance checks bound work. Up to 32 trusted observations reduce to at most four neutral track/source/timestamp uncertainty summaries. Every result stays NOT_ANALYZED, source authenticity NOT_ATTESTED, liveness NOT_ASSESSED and action NONE, with assisted fallback. Denied work returns no partial observations.

No application path invokes this package; no production owning adapter, public endpoint, persistence, migration, capture, challenge or model execution exists. A future provenance owner must atomically recheck authorization before private access; comparing snapshots cannot create a transaction across owners. Existing UI, RLS/session/CSRF and SFU boundaries are preserved. See [ADR 014](../adr/014-private-pad-metadata-and-source-uncertainty.md).

## Technologies and implementation details

Uses existing Python 3.12.14, Pydantic 2.14.0, asyncio and pytest 9.1.1. No new dependency, framework, model or dataset was installed/acquired. No attack-quality metric is recorded. Future runtime/data choices remain in the [dependency inventory](DEPENDENCY_AND_SOFTWARE_REQUIREMENTS.md).

## Tests, challenges and outcome

Five focused synthetic private-port cases pass in 0.38 seconds (JUnit 0.337; zero failures/errors/skips). They cover strict immutable/UTC/time/source/count bounds and rejected payload/outcome injection; absent model/runtime without provenance access; wrong tenant/student/attempt/policy/lease, inactive/revoked scope and missing distinct PAD approval; neutral bounded metadata with no liveness/identity claim; timeout, clock reversal, expiry, in-work model/provenance/choice changes and sanitized errors.

Review found a final-time authority expiry boundary and made the camera source binding explicit; both are covered before the final pass. Initial checks also corrected line-length formatting, loop-callback capture and differently typed reused loop variables. Those failed Ruff/Mypy raw logs were overwritten by final clean reports rather than archived separately; this limitation is recorded in evidence. All pytest attempts passed. Ruff/format, Mypy for five files with imports followed silently, Bandit zero findings/errors/skips over 450 source lines, secret scan and source boundary pass. No full baseline, actual owning PostgreSQL/API integration, browser check or image scan was rerun for this unmounted package. [Evidence](evidence/SPRINT_14.json) records source and the nine-file hashed archive. Full Sprint14/model acceptance remains false.

Reproduce from `apps/api` using `.venv/Scripts/python.exe -m pytest tests/presentation_attack/test_core.py`; only synthetic metadata is used.

### Owning Metadata Integration and Video-Only Verification — 2026-10-23
- **Three disposable PostgreSQL RLS cases** passed in 12.38s (`integration_tests/test_pad_database.py`), covering:
  - Strict attempt owner/roster/device-lease binding for PAD admission.
  - Policy acknowledgement, separate distinct choice, optimistic revisions, dispatch limits (64 checks max, 5s cooldown), and session revocation.
  - Forced-RLS cross-tenant isolation, immutable receipts/checks, replay protection, and atomic audit logging.
- **Two video-only authority and persistence cases** passed in 4.92s (`integration_tests/test_video_only_database.py`), verifying:
  - Database triggers reject any non-video insert (microphone, audio, screen_share_audio) on `evidence_recordings` and `evidence_segments`.
  - Signaling gateway accepts video camera/screen tracks and actively terminates prohibited audio tracks.
- **Full Alembic migration round-trip** (0001 through 0015 upgrade -> downgrade -> upgrade) verified with zero leftover tables on downgrade.
- **Unit and boundary checks**:
  - `tests/presentation_attack/test_core.py`: 5 passed.
  - `tests/exams/test_pad_settings.py`: 2 passed.
  - `tests/evidence/test_video_container.py`: 2 passed.
  - `tests/test_module_boundaries.py`: 1 passed (strict boundary protocols).
  - API unit suite: 465 passed, 1 skipped (symlinks), 0 failures.
  - Frontend Vitest suite: 109 passed across 18 test files, 0 failures.

## Academic notes

The software result is contract-only and reproducible on branch `feature/antigravity-software`. APCER/BPCER/ACER, genuine/print/screen-replay coverage, domain/lighting/camera robustness and source authenticity remain NOT EVALUATED because actual model training belongs to Codex. No claim of virtual-camera/deepfake prevention, liveness or automated misconduct detection follows from technical metadata. Real model acceptance is tracked in [Codex Model Integration Handoff](../ml/CODEX_MODEL_INTEGRATION_HANDOFF.md).
