# Enrollment development

Sprint 12 adds `/app/enrollment` for active institutional students and university administrators. Use synthetic local identities provisioned through the existing authorization/directory runbooks. This page handles notice, choice, assistance and reference metadata. It does not start a camera or accept image/vector uploads.

An administrator publishes an immutable policy revision with notice text, reference/choice lifetimes and a processing-basis approval digest/expiry. The default policy is disabled. An enabled record is an institutional declaration; the application does not independently verify its legal validity. A student must acknowledge the exact current notice/version/digest to choose biometrics. Decline, assistance requests and withdrawal remain available independently. Assistance approval records a support decision, never a verified identity.

Metadata API under `/api/v1/enrollment`:

| Method/path | Authority and behavior |
| --- | --- |
| GET `/policy` | Own active student or institution university administrator; current notice or null |
| POST `/policies` | Institution university administrator; expected version and immutable command receipt |
| GET `/me` | Own active student; current choice, assistance and reference metadata |
| POST `/choices` | Own active student; expected revision, biometric notice binding |
| POST `/withdraw` | Own active student; revoke active reference and clear encrypted payload |
| POST `/assistance` | Own active student; support request independent of biometric choice |
| GET `/assistance` | Institution university administrator; bounded pending queue |
| POST `/students/{id}/assistance` | Institution university administrator; pending request decision/reason |
| POST `/references/{id}/delete` | Own active student; clear active payload while retaining audit metadata |

All mutations require the existing same-origin cookie and fresh CSRF token. Unknown input fields are rejected. Optimistic revisions prevent stale actions; matching command retries do not restore withdrawn/deleted references. Current authorization, directory eligibility, policy, expiry and quality capability are read within the owning transaction. The tenant lock serializes mutations against authorization changes. Audit and command receipts commit with their mutation; audit failure rolls everything back.

Migration `0012` adds four forced-RLS tables. Composite foreign keys bind tenant, student, policy and model. Policy/command history and reference anchors are immutable. The runtime role has no DELETE privilege. Reference erasure changes state and nulls nonce/ciphertext; it preserves metadata required for audit. This is logical removal from current PostgreSQL rows, not a claim of physical erasure from WAL, replicas, backups or process memory.

The private repository accepts bounded embeddings only through a backend `QualityPort` plus `TemplateSealer`; tests supply finite synthetic values. The ordinary app configures neither a sealer nor an accepted quality runtime; `capture_available` is always false and quality stays `NOT_ANALYZED`. There is no public template upload/decrypt endpoint, model score or successful identity claim. Never expose a permissive test quality adapter in production. A real private worker, accepted face-quality/embedding models, trusted provenance, managed keys and approvals are still required.

AES-256-GCM uses a purpose-separated operator key and random nonce. Authenticated context binds tenant/student/reference/model/policy/version/expiry. Private command fingerprints use a separately derived HMAC key instead of storing an unkeyed embedding hash. The current primitive supports one injected key; production key storage, rotation/versioning, backup erasure and periodic cleanup remain open. Expired/invalid references are denied immediately on private access; `/me` and private access clear invalid payloads opportunistically. No scheduled cleanup service is claimed. If an account stops visiting or loses eligibility, payload bytes can remain stored past expiry because owner authorization precedes cleanup; a bounded privileged sweep is required before enabling real collection. Revoked owners cannot decrypt those bytes through this repository.

Focused local verification:

```powershell
apps/api/.venv/Scripts/python.exe scripts/authorization_integration.py --mode enrollment
apps/api/.venv/Scripts/python.exe -m pytest apps/api/tests/enrollment/test_core.py -q -o pythonpath=apps/api/src
```

The integration runner creates its own disposable PostgreSQL database, applies migrations, uses a limited runtime role and checks down/up after the selected cases. Its private quality fixture and finite synthetic vectors prove software gates and encryption only. Browser layout fixtures intercept metadata APIs; they do not prove backend authorization, biometric quality, physical devices or comprehensive accessibility. See the source-bound [Sprint 12 evidence](../progress/evidence/SPRINT_12.json) for actual results.

Do not downgrade a database holding real references. The local down/up rehearsal discards only its disposable database. Deployment, real participant collection and model/data acquisition require their separate approvals.
