# Threat model baseline

Method: STRIDE-informed data-flow review. Status reflects Sprint 01 only.

| Asset / boundary | Primary threat | Sprint 01 control | Residual work |
|---|---|---|---|
| Browser to API | spoofing, CSRF, token theft | no business mutations; credentialed typed client; no bearer-token persistence | OIDC/BFF, CSRF, origin checks in Sprint 02 |
| API errors/logs | information disclosure, log injection | opaque request IDs, UUID validation, safe error envelope, structured minimal request log | centralized redaction/telemetry |
| Tenant resources | IDOR/BOLA, privilege escalation | no tenant resources yet; deny-by-default requirement recorded | policy engine and negative matrix in Sprint 03 |
| Legacy frontend calls | obsolete untrusted actions | disabled global legacy adapter unless explicitly enabled | replace per owning sprint |
| Infrastructure ports | network exposure | Compose maps dependencies to loopback; no-new-privileges and memory caps | private deployment networks, secrets, TLS |
| Supply chain | malicious/vulnerable dependency | lockfiles, npm audit, pip-audit, pinned Python packages | image/SBOM/signature controls |
| Media/biometrics | disclosure, unauthorized collection | no collection implemented; permissions denied in static web container | scoped media grants, private evidence, consent |
| Models | code execution, fabricated output | no model loader or weights; model artifacts gitignored | quarantine importer in Sprint 11 |

Continuous scenarios are tracked from the master contract: cross-tenant IDOR, role escalation, callback replay, CSRF, unauthorized media join, stale access, evidence URL theft, double attempts, duplicate events, malicious files, forged PTS, missing segments, biometric leakage, webhook SSRF, poison messages, unsafe migrations, weak KMS, mass export, and dependency compromise.

