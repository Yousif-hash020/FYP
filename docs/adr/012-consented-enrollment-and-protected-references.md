# ADR 012: Consent-bound enrollment and protected identity references

Status: initial contract/crypto core verified on 15457dd, 2026-10-20; eight focused cases/types/scoped static scan pass. Full enrollment acceptance is pending. Authority: consolidated handover Sprint 12, with later focused main-component testing/progression. Sprint 11 software foundations are verified; its real ML workstream remains open.

## Enrollment authority

Institutional policy must supply an explicitly approved processing basis, versioned notice, bounded reference retention and current expiry. Those are server-owned policy records, not flags a student or model can self-approve. A participant choice binds the exact current notice and policy. A later notice/policy revision, withdrawal, expired basis or wrong student/tenant invalidates biometric eligibility. Authentication and roster/scope verification remain owning-domain responsibilities.

An assisted non-biometric route is available independently of biometric consent. Declining or withdrawing cannot be replaced with a hidden camera capture. Staff assistance requires its own authorization and audit; the participant-facing path must remain accessible and state what happens next. The initial contract cannot itself grant a browser/media capability or authorize collection of real biometrics.

No approved model capability means MODEL_NOT_CONFIGURED, with no invented face count, quality score, landmark, embedding or successful enrollment. Real face/landmark/lighting/blur/occlusion/multiple-face checks require an accepted model and independent evaluation. Recording permission alone does not provide a biometric-processing basis.

## Minimal protected references

Keep capture, quality assessment and template production in a private, bounded worker. The normal API should handle consent, reference metadata and audit instead of public raw-image/template uploads. Store only the required encrypted minimal reference; raw-image persistence is disabled unless separately justified and approved.

The private primitive accepts only 16?2048 finite float32 embedding dimensions, with no raw image input. The initial encryption primitive uses purpose-separated HKDF and AES-256-GCM with a fresh nonce. Authenticated context binds institution, student, reference UUID/version, exact model revision, policy version and expiry. Different students/tenants/versions cannot reuse a ciphertext. Opening must enforce expiry and integrity. Encryption of opaque synthetic template bytes proves those software properties, not biometric validity or source authenticity.

Future persistence must enforce forced tenant RLS, immutable reference anchors, current withdrawal/revocation before and after access, expiry cleanup, key/access controls and audited deletion. A stateless sealing primitive cannot replace those durable checks. No such persistence or enrollment capture endpoint is accepted by this initial slice.

## Verification and limits

Focus on own-student/tenant authorization, approved/current notice and processing basis, withdrawal/expiry, missing-model outcomes, assisted-path independence, authenticated encryption isolation and tamper rejection. Use synthetic bytes only. Do not claim real enrollment, accessibility acceptance, durable deletion, model-quality correctness or full Sprint 12 acceptance until those components are implemented and exercised. Large model/data acquisition and real biometric collection retain the separate Part 12 approval gates.
