# Engineering controls matrix

This is a traceability aid, not a certification or legal-compliance claim.

| Baseline | Engineering control | Evidence |
|---|---|---|
| OWASP ASVS 5.0 input/error/logging principles | validated request ID; safe error envelope; no stack traces | `apps/api/tests/test_health.py` |
| OWASP ASVS 5.0 configuration principles | environment settings; production docs disabled; no committed secrets | `apps/api/src/neuroproctor/common/config.py`, `.env.example` |
| OWASP API Security Top 10 | object authorization and tenant denial designated release invariants | `docs/threat-model/baseline.md` |
| OWASP ASVS 5.0 authentication/session controls | OIDC code + PKCE, signed token validation, server-side revocable sessions, secure cookie policy | `apps/api/tests/identity/test_oidc.py`, `test_service.py`, `test_routes.py` |
| OWASP ASVS 5.0 CSRF/redirect controls | exact Origin plus session-bound CSRF; local redirect validation | `apps/api/tests/identity/test_routes.py`, `test_service.py` |
| OWASP API Security Top 10 resource controls | hashed opaque Redis keys, bounded login rate, no client role input | identity store/service and OpenAPI contract tests |
| NIST SP 800-63-4 federation/session principles | federation identifiers, nonce/replay protection, session expiry/revocation; assurance level not claimed | ADR-002 and Sprint 02 evidence |
| NIST AI RMF | observations are uncertain; no automated sanctions or quality claims | `/api/v1/meta`, master contract |
| OWASP ASVS 5.0 authorization / API BOLA-BFLA principles | trusted tenant/principal, current status/assignments, owner/exact-scope checks, strict provisioning DTO, last-admin protection | authorization policy matrix and real PostgreSQL API integration suite |
| OWASP ASVS 5.0 session invalidation principles | durable database session generations, no revival after reactivation despite clock disagreement, fail closed on authorization database outage | identity durable-status tests; authorization database reactivation/outage checks |
| OWASP ASVS 5.0 data/audit integrity principles | composite tenant FKs, transaction-local forced RLS, separate non-bypass runtime role, atomic append-only audit | migrations 0001–0004; database isolation, audit and rollback tests; ADR-003 |
| OWASP API resource consumption principles | bounded DB pool/timeouts, JSON body cap including chunked input, pagination caps, per-identity privileged mutation rate budget | body-limit tests, authorization API rate-limit check; measured synthetic authorization reads |

| OWASP ASVS 5.0 authorization/data minimization principles | directory issuer/tenant derived from session, owner/admin detail, no role/category conflation, separate support DTO, no raw subject/CSV/error reflection | directory contracts and real PostgreSQL role/tenant/support tests; ADR 004; Sprint 04 hashed verification evidence |
| OWASP API resource/integrity principles | strict 48 KB/50-row CSV contract, tenant/key replay safety, atomic profile/principal/audit transaction, revision conflicts | directory import/rollback/concurrency tests; real browser/API fixture; Sprint 04 hashed verification evidence |

Control identifiers and detailed test references will be added only as the relevant modules exist and can be verified.

Sprint 05 verified: exam publication CSRF, immutable version history,
current tenant/status/enrollment/assignment checks and schedule serialization map to
the above authorization/input/data-integrity principles. Hashed evidence is recorded
in `docs/progress/evidence/SPRINT_05.json`; this is not
institutional monitoring approval, legal compliance or a certification.

Sprint 06 verified at `672d9d4` (hashed evidence `docs/progress/evidence/SPRINT_06.json`): server-authoritative clock/current-policy
acknowledgement, same-attempt retries, current owner/enrollment/assignment, session/
device leases, supervised alternatives and non-punitive disconnection handling.
References: Attempts unit/real-PG/browser tests, ADR 006, runbook and progress record.
No biometric assurance, accessibility acceptance or lawful-basis approval is claimed.

Sprint 07 controls verified by full gates at `039aae1` (hashed evidence in
`docs/progress/evidence/SPRINT_07.json`): Media current-
eligibility/tenant/role/device enforcement maps to object authorization, cookie/
Origin admission to CSWSH protection, server-only SFU Bearer and response redaction
to credential minimization, and bounded signaling/control/durable guard cleanup to
resource and session-revocation principles. References: ADR 007, media unit/actual-
PG/SFU/browser tests and local development runbook. Actual synthetic fixtures are
not permission to collect real biometric data or proof of deployment compliance.

