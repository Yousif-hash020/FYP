# Threat model baseline

Method: STRIDE-informed data-flow review. Sprints 01–04 passed their engineering gates; evidence is recorded per sprint. No institutional deployment certification is claimed.

| Asset / boundary | Primary threat | Implemented controls | Residual work |
|---|---|---|---|
| Browser to API | spoofing, CSRF, token theft | OIDC code + PKCE; state/nonce/signature/issuer/audience/time validation; HttpOnly server session; CSRF plus exact Origin on logout; no browser bearer tokens | production IdP/TLS validation and broader mutation coverage |
| OIDC callback | callback replay, token substitution, key rotation abuse, open redirect | one-time transaction pop; strict ID-token validation; unknown-`kid` refresh; local-path allowlist; fail-closed errors | university IdP staging and deactivation-event integration |
| Session store | fixation, stolen/revoked session, identifier disclosure | high-entropy rotation after callback; hashed Redis keys; TTL; logout and subject-wide revocation | operational Redis HA and incident response |
| API errors/logs | information disclosure, log injection | opaque request IDs, UUID validation, safe error envelope, structured minimal request log | centralized redaction/telemetry |
| Tenant resources | IDOR/BOLA, privilege escalation | trusted principal/tenant mapping, current roles/status, owner/exact resource-scope policy, composite FKs, transaction-local forced RLS, role/status audit | connect trusted exam/attempt scope owners in their sprints; independent review |
| Directory / roster | PII exposure, category-to-role escalation, cross-tenant import, stale update | owner/admin detail, admin-only lists/import/roster writes, issuer-derived fingerprint provisioning with no roles, expected revisions, tenant FKs/RLS and atomic audit; Sprint 04 verified | approved real-data onboarding and future exam eligibility rechecks |
| CSV import | formula/control characters, huge batches, duplicate replay, partial commit | exact headers, strict bounded parsing, 48 KB/50-row cap, no filesystem/URL inputs, hash/idempotency receipt, tenant lock, whole-batch rollback | independent review; no automatic CSV exports or spreadsheet execution |
| Exams / publication | forged published state, schedule double booking, invented scope, stale roster/status, policy tamper | strict UTC/revision DTOs; server-only lifecycle; current Directory/Authorization eligibility; explicit invigilator business assignment plus exact scope; append-only policy history/FK; tenant locks and RLS | Sprint 05 full verification pending; university monitoring approval; future Attempts effective policy acknowledgement |
| Font assets | external browser tracking/dependency outage | original families/weights self-hosted, exact OFL-1.1 packages, full public notices, no font CDN CSP permission | full browser/build/image regression and institutional redistribution review |
| Support preferences | sensitive metadata exposed in lists or logs | separate owner/admin API, two booleans only, no diagnoses, no list/import fields, opaque access audit | institutional lawful basis, encrypted deployment storage/backup and lifecycle governance |
| Privilege changes | stale role, self-escalation, concurrent last-admin loss | university-admin-only strict DTOs, exact Origin/CSRF and rate budget, tenant lock/re-read, atomic immutable audit | independent review, institutional onboarding approval |
| Deactivation | old cookie revived after reactivation, cache bypass, distributed-clock disagreement | durable database session generation and status checked on identity/resource requests; no cached-authority fallback; issuance timestamps never authorize revival | IdP deactivation webhook/operational integration |
| DB / body resources | connection/JSON exhaustion | five-connection no-overflow runtime pool, bounded connect/command deadlines, 64 KiB JSON limit including chunked input, capped pagination | production capacity, network rate/timeout controls and release benchmarks |
| Legacy frontend calls | obsolete untrusted actions | disabled global legacy adapter unless explicitly enabled | replace per owning sprint |
| Infrastructure ports | network exposure | Compose maps dependencies to loopback; pinned Keycloak dev image; no-new-privileges and memory caps | private deployment networks, external secrets, TLS |
| Supply chain | malicious/vulnerable dependency | lockfiles, npm audit, pip-audit, digest-pinned images, checksum-verified upstream patches; seven image and three IaC critical/high scans passed | release SBOM/signatures, continuous rescans and institutional license approval |
| Media/biometrics | disclosure, unauthorized collection | no collection implemented; permissions denied in static web container | scoped media grants, private evidence, consent |
| Models | code execution, fabricated output | no model loader or weights; model artifacts gitignored | quarantine importer in Sprint 11 |

Continuous scenarios are tracked from the master contract: cross-tenant IDOR, role escalation, callback replay, CSRF, unauthorized media join, stale access, evidence URL theft, double attempts, duplicate events, malicious files, forged PTS, missing segments, biometric leakage, webhook SSRF, poison messages, unsafe migrations, weak KMS, mass export, and dependency compromise.

