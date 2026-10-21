# ADR 014: Private PAD metadata and source uncertainty

Status: initial private software foundation, 2026-10-22. Full Sprint 14 and model acceptance remain open. Authority: the authoritative Sprint 14 requirements, Part 12 Stage E and the later focused-testing instruction.

Use an unmounted `presentation_attack` package with existing Python, Pydantic and asyncio. Its scope is bounded private metadata, without capture, decoding, inference, templates, challenges, public endpoints or persistence. Default scope, model and provenance ports are unavailable. No existing application path invokes this package.

The binding identifies tenant, student, attempt, exam, exam policy, camera source, device lease, and a distinct PAD notice/policy/choice revision. Current owning authorization must check the real session, membership, student, attempt, acknowledgement and lease. PAD purpose, notice, declared basis/expiry and participant choice are separate from camera permission, enrollment consent and verification choice. A private snapshot is not a durable authorization grant or institutional legal approval.

Requests and trusted metadata windows are limited to ten seconds, with at most 32 observations and four technical summary codes. Wall-clock and monotonic checks bound elapsed work; asynchronous timeout and fresh gates cover every awaited stage. Recheck scope, model approval and trusted provenance before release. Future owning provenance adapters must atomically recheck current authorization before accessing metadata; the orchestration cannot create a transaction across independent owners by comparing snapshots.

Accepted model metadata does not execute a model. Missing or expired model approval returns `MODEL_NOT_CONFIGURED`; an unavailable runtime returns `MODEL_RUNTIME_UNAVAILABLE`, before provenance access. No production catalog or trusted media adapter is implemented in this initial slice. Future catalog composition must use the exact `presentation_attack` task and current registry approval/revocation checks, without fabricated analysis frame or recording IDs.

The deterministic reducer can summarize trusted track/source changes, timestamp gaps and timestamp ordering as technical uncertainty. It does not classify replay, photographs, virtual cameras, deepfakes, identity, liveness or misconduct. Continuous metadata is also insufficient to attest webcam authenticity. Results are always `NOT_ANALYZED`, source authenticity `NOT_ATTESTED`, liveness `NOT_ASSESSED`, automatic action `NONE`, with assistance available. Denied or unavailable work discloses no partial observations.

Synthetic private-port cases establish contract and failure behavior only. Approved attack scenarios, genuine/print/screen-replay evaluation, APCER/BPCER/ACER, model/runtime acceptance, actual owning adapters and accessibility fallbacks remain required before the detection feature can be accepted. No model, dataset, framework download, training or real participant collection is authorized by this foundation.

Exact source and focused evidence are recorded in [Sprint 14](../progress/SPRINT_14.md) and its evidence file. Preserve earlier Sprint 13 metadata/UI acceptance separately from real identity verification.
