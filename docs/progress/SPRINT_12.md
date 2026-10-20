# Sprint 12 - Secure Biometric Enrollment, Consent and Alternatives

## Identification

Status: IN PROGRESS, initial consent and template-protection core. Started 2026-10-20 after focused Sprint 11 software-foundation verification. Full Sprint 11 ML execution/quality work remains open; the later user instruction permits focused software progression. No full Sprint 12, real enrollment or biometric-quality acceptance is claimed.

## Original requirements and acceptance

**Objective:** Establish protected quality-checked student identity reference enrollment.

**Implement:** Explicit approved processing basis/notice, authorized identity capture, face/landmark and quality assessment (lighting, occlusion, blur, multiple faces), encrypted minimal embeddings/templates, strict key/access controls, reference version/expiry/revocation/deletion, per-tenant and per-student isolation, audit, consent withdrawal handling as required, assisted non-biometric fallback and accessible UX. No raw biometric capture without institutional/participant authorization.

**AI track:** Evaluate appropriate licensed face detection/quality models and independently test localization and robustness. Synthetic mock flows only prove contracts, not biometric correctness.

**Acceptance gate:** Unauthorized/invalid/low-quality enrollment denial, encryption and template isolation, cleanup and withdrawal, supervised alternatives, audit, accessibility, quality evaluation and documented external approval blockers.

## Initial implementation scope

This slice contains metadata-only notice/participant-choice/withdrawal contracts and server-context enrollment eligibility checks, plus minimal private template encryption on source 15457dd. The assisted non-biometric path remains independent of biometric consent. Wrong student/tenant, inactive authorization, missing/expired approved basis, changed notice, withdrawal and unavailable quality model must deny biometric eligibility. No fake quality score, face count, landmark or embedding is generated.

Template sealing is an isolated cryptographic primitive using existing cryptography, purpose-separated HKDF, random-nonce AES-256-GCM and authenticated tenant/student/reference/model/policy/version/expiry context. It does not provide a public image/template upload or capture service. Only bounded 16?2048 finite float32 dimensions enter the private encryption primitive. Synthetic template values exercise software isolation/integrity only; no real biometric input is collected or processed.

See [ADR 012](../adr/012-consented-enrollment-and-protected-references.md). This initial core has no enrollment database table/migration, capture/quality worker, consent persistence/API, durable deletion or enrollment UI. Those owning components and actual authorization checks remain to be integrated; a helper contract cannot replace institutional approval or durable revocation.

## Verification and next work

Initial source 15457dd passes eight focused cases in 0.451 seconds with zero failures/errors/skips. Ruff/Mypy pass for the four source/test files; scoped Bandit has zero findings/errors. Cases exercise metadata-only requests, owner/tenant denial, approved/current basis/notice/choice/expiry/withdrawal, assisted-path independence, honest model/runtime absence, finite float32 vector bounds, randomized encryption, every authenticated context field, tampering, wrong key, expiry and explicit active=False denial. The current-authority snapshot and active flag are caller-supplied trusted inputs; these tests do not establish actual persisted consent or withdrawal. See [evidence](evidence/SPRINT_12.json) and its hashed archive. Next: bind consent/reference metadata to forced-RLS persistence and current roster/student authority, then implement the assisted path and private quality-gated reference flow with actual current authorization, withdrawal/expiry/deletion/audit and accessible UI. Preserve the explicit missing-model path until accepted face-quality capability exists. Real model quality and institution/participant approvals remain separate external gates.
