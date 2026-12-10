# ADR 012: Consent-bound enrollment and protected identity references

Status: consent, persistence, protected-reference and assisted UI software implemented; focused verification 2026-10-21. Full enrollment/model acceptance remains pending. Authority: consolidated handover Sprint 12 and later focused main-component testing/progression. Sprint 11 software foundations are verified; its real ML workstream remains open.

## Enrollment authority

Institutional policy must supply an explicitly approved processing basis, versioned notice, bounded reference retention and current expiry. Those are server-owned policy records, not flags a student or model can self-approve. A participant choice binds the exact current notice and policy. A later notice/policy revision, withdrawal, expired basis or wrong student/tenant invalidates biometric eligibility. Authentication and roster/scope verification remain owning-domain responsibilities.

An assisted non-biometric route is available independently of biometric consent. Declining or withdrawing cannot be replaced with a hidden camera capture. Staff assistance requires its own authorization and audit; the participant-facing path must remain accessible and state what happens next. The initial contract cannot itself grant a browser/media capability or authorize collection of real biometrics.

No approved model capability means MODEL_NOT_CONFIGURED, with no invented face count, quality score, landmark, embedding or successful enrollment. Real face/landmark/lighting/blur/occlusion/multiple-face checks require an accepted model and independent evaluation. Recording permission alone does not provide a biometric-processing basis.

## Minimal protected references

Keep capture, quality assessment and template production in a private, bounded worker. The normal API should handle consent, reference metadata and audit instead of public raw-image/template uploads. Store only the required encrypted minimal reference; raw-image persistence is disabled unless separately justified and approved.

The private primitive accepts only 16?2048 finite float32 embedding dimensions, with no raw image input. The initial encryption primitive uses purpose-separated HKDF and AES-256-GCM with a fresh nonce. Authenticated context binds institution, student, reference UUID/version, exact model revision, policy version and expiry. Different students/tenants/versions cannot reuse a ciphertext. Opening must enforce expiry and integrity. Encryption of opaque synthetic template bytes proves those software properties, not biometric validity or source authenticity.

Migration 0012 now supplies four forced-RLS tables, composite tenant foreign keys, immutable policies/events/reference anchors and one active reference per student. Current authorization and directory owning ports gate operations. Unique commands/expected revisions, tenant write locking, atomic audit and terminal reference states prevent stale actions and resurrection. The public API exposes metadata only; the ordinary application has no sealer/capture ingress and the private quality port defaults to unavailable. Separate HMAC command fingerprints avoid unkeyed template hashes.

Withdrawal/deletion clear nonce/ciphertext with audit in the same transaction. Private access rechecks current authority, consent/policy/expiry and model capability. Invalid/expired references are denied; authorized access clears their bytes opportunistically. Unattended expiry and ineligible owners require a future bounded privileged sweep. One injected key supports the private primitive; managed key storage/rotation and backup/WAL erasure remain open. Current-row erasure is not a physical-media erasure guarantee.

## Verification and limits

Three actual PostgreSQL/API cases and focused contract/crypto and rendered UI/service cases establish software authorization, transaction, isolation and current-row erasure using synthetic values. Browser fixtures establish layout only. Actual private capture/quality runtime, model robustness, institution/participant approvals, full accessibility, scheduled retention and production acceptance remain separate gates. See the [runbook](../runbooks/enrollment-development.md) and [evidence](../progress/evidence/SPRINT_12.json). Large model/data acquisition and real biometric collection retain their separate Part 12 approval gates.
