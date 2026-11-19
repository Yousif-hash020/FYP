# Facial pipeline integration contract findings

Client date: 2026-10-30. Hardware: ASUS TUF Gaming F15 FX506LI, i5-10300H (4C/8T), ~32 GiB RAM, GTX 1650 Ti 4 GiB, driver 617.42, torch 2.9.1+cu126. Artifacts/hashes: [manifest](../model_cards/artifacts.json). No training or application promotion was performed.

Canonical, complete instructions: [CODEX_FACE_PIPELINE_HANDOFF.md](../handover/CODEX_FACE_PIPELINE_HANDOFF.md). The package is independently loadable and ready for an owner-reviewed **private diagnostic** integration. It is not enabled in the application and is not qualified for real examinations.

The actual existing `neuroproctor.modules.observations.contracts.FrameObservation` is imported lazily by compatibility.py and validated in an actual integration test. Because its `HeadPoseObservation.confidence` requires a numeric value, geometric output with null confidence cannot truthfully map to positive pose observations. Its schema also has no face-count/box or separate approximate-eye fields. The current adapter therefore returns NOT_ANALYZED, pose null, uncertainty 1.0 and head capability NOT_ANALYZED. person_count zero in this standalone unavailable envelope is not an observed absence; never overwrite the phone/person owner's observed result with it.

Only Antigravity should patch shared contracts/consumers, register accepted model hashes, merge independent capabilities, connect existing authorized RGB frames and handle retention. Exact proposed confidence change and field/mapping requirements are in the canonical handoff. No duplicate API, database, identity system, inference service or LiveKit connection is created. Face count never represents body/person count.

The package requires an injected current-authority callback and scopes state by institution/attempt/session/generation. It authorizes before/after inference, bounds sessions/sampling, rejects replay and resets calibration on loss/gaps. Authenticated model callers must also enforce existing consent/policy, lease ownership and publication checks. A UUID is not an authorization token. No permissive fallback or independent reference lookup exists.

Optional verification/PAD stay disabled. Verification's real owning reference/runtime ports are metadata-only; a reference-byte capability needs explicit owning work and cannot be bypassed. PAD scores remain unqualified; no presentation-attack observation is published. Default temporal observations are off. When enabled privately they carry UNVALIDATED_DIAGNOSTIC and HUMAN_REVIEW_ONLY, never discipline/severity.

Tests and commands are in the canonical handoff. Model/license/source/dependency manifests accompany the local wheel. Independent face/head/eye F1, verification security metrics, PAD attack metrics, source/data rights and long-duration/multi-stream capacity remain unresolved. Scope: FUNCTIONAL_TEST_PASSED and technical handoff complete; exam acceptance and positive backend integration are not complete.
