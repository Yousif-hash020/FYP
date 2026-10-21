# Sprint 12 - Secure Biometric Enrollment, Consent and Alternatives

## Identification

Status: focused consent/reference/assisted software VERIFIED, 2026-10-21, backend ca62bcc and final UI 843ffc4. Started 2026-10-20 after focused Sprint 11 software-foundation verification. Consent/API/persistence and assisted UI are implemented; real biometric collection and full Sprint 12/model acceptance remain false. Later user instructions authorize focused main-component checks and software progression separately from unavailable models.

## Original requirements and acceptance

**Objective:** Establish protected quality-checked student identity reference enrollment.

**Implement:** Explicit approved processing basis/notice, authorized identity capture, face/landmark and quality assessment (lighting, occlusion, blur, multiple faces), encrypted minimal embeddings/templates, strict key/access controls, reference version/expiry/revocation/deletion, per-tenant and per-student isolation, audit, consent withdrawal handling as required, assisted non-biometric fallback and accessible UX. No raw biometric capture without institutional/participant authorization.

**AI track:** Evaluate appropriate licensed face detection/quality models and independently test localization and robustness. Synthetic mock flows only prove contracts, not biometric correctness.

**Acceptance gate:** Unauthorized/invalid/low-quality enrollment denial, encryption and template isolation, cleanup and withdrawal, supervised alternatives, audit, accessibility, quality evaluation and documented external approval blockers.

## Implemented software

The current slice composes actual authorization and directory owning ports with immutable notice policies, optimistic participant revisions, idempotent commands, assistance decisions and encrypted reference metadata. Migration 0012 adds four forced-RLS tables with tenant composite foreign keys, immutable policy/event history, immutable reference anchors and one active reference per student. The limited runtime role cannot delete rows. Audit and mutations share a transaction; audit failure rolls back the mutation. The initial contract/crypto source was 15457dd.

Students at `/app/enrollment` read the exact notice, explicitly acknowledge it before choosing biometrics, decline, request assistance, withdraw and remove reference payloads. Institution university administrators publish policies and decide pending assistance requests. The page retains the existing dashboard layout, labelled controls, wrapping actions and typed fresh-CSRF services. Assistance remains available without biometric consent; approval records a support decision, never verified identity. Policy approval is labelled as an institutional declaration, not independently verified legal validity.

Template sealing is an isolated cryptographic primitive using existing cryptography, purpose-separated HKDF, random-nonce AES-256-GCM and authenticated tenant/student/reference/model/policy/version/expiry context. It does not provide a public image/template upload or capture service. Only bounded 16-2048 finite float32 dimensions enter the private encryption primitive. Synthetic template values exercise software isolation/integrity only; no real biometric input is collected or processed.

The private quality port defaults to unavailable. The public application configures neither a sealer nor an accepted quality runtime; `capture_available=false` and quality `NOT_ANALYZED` remain explicit. No public image/vector/decrypt ingress exists. Tests inject finite synthetic vectors and a private quality fixture, never a production TEST_MODE. Private command receipts use a separately derived HMAC key rather than an unkeyed embedding hash.

Withdrawal/deletion clear active nonce/ciphertext in the audited transaction. Private reads recheck current ownership, student eligibility, policy, choice, expiry and model capability. Matching old commands cannot restore erased bytes. Invalid/expired references are denied and authorized access clears their bytes opportunistically. Accounts that stop visiting or lose eligibility still require a future privileged cleanup sweep. Current-row nulling does not physically erase WAL, replicas, backups or process memory. Managed key storage/rotation and scheduled retention remain open. See [ADR 012](../adr/012-consented-enrollment-and-protected-references.md) and the [development runbook](../runbooks/enrollment-development.md).

## Verification and next work

Three actual PostgreSQL/API scenarios passed in 12.10 seconds, zero failures/errors/skips. They cover role/tenant/owner/CSRF denial, exact notice/stale revisions, replay, role/directory revocation, policy-independent assistance/withdrawal, admin decisions, audit rollback, private quality rejection, encrypted persistence/current retrieval, forced RLS/pool reset, composite foreign keys, immutable anchors, timed expiry, deletion and withdrawal. Fresh migrations 0001-0012 upgraded, downgraded to base and upgraded again; only the runner's disposable database was removed.

Eight contract/crypto cases passed in 0.40 seconds; five rendered UI/service cases passed. Ruff, strict Mypy for 11 source files, generated OpenAPI/types, TypeScript, frontend lint/build, source boundary, secret scan and scoped Bandit passed. The build retains its existing chunk-size advisory. Four desktop/mobile metadata-fixture cases and independent round-2 design review passed; fresh withdrawn-state views cover 1440/768/375 pixels. Checks and evaluation are recorded separately in [evidence](evidence/SPRINT_12.json). Intercepted browser metadata proves layout/interaction only; PostgreSQL cases prove backend behavior.

No new dependency, framework, dataset or weights were acquired. This slice uses the existing locked FastAPI/Pydantic/SQLAlchemy/asyncpg/Alembic/cryptography and React/TypeScript/Axios stack. Real private capture/quality/embedding worker, trusted provenance, accepted independently evaluated models, institutional/participant approvals, managed keys, unattended cleanup and comprehensive accessibility remain open. Software progression to Sprint 13 keeps those gates explicit; no real enrollment, model metric, production or complete Sprint 12 acceptance is claimed.
