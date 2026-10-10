# Sprint 02 — Identity and Session Authentication

- Owner: Identity
- Status: PASS
- Started: 2026-10-10T02:22:56+05:00
- Dependencies: Sprint 01 PASS; OIDC provider; Redis session store; browser cookies

## Goal and boundaries

Implement OIDC Authorization Code with PKCE against local Keycloak/configurable university IdP, with server-side revocable browser sessions. This sprint authenticates identities but does not provision application roles, authorize tenant resources, or create university directory records; those controls begin in Sprints 03–04.

## UI and API changes

- Preserve `/login` styling while replacing password collection with university SSO initiation.
- Keep `/register` only as an informational route; no insecure self-registration.
- Add `GET /api/v1/auth/login`, `GET /api/v1/auth/callback`, `GET /api/v1/auth/session`, `GET /api/v1/auth/csrf`, and CSRF-protected `POST /api/v1/auth/logout`.
- Use secure HttpOnly session and OIDC-transaction cookies; no bearer tokens in URLs or browser storage.

## Persistence, events, and privacy flow

OIDC transactions and sessions are short-lived server-side records in Redis, keyed by hashes of opaque random cookie identifiers. Store only issuer, subject, display/email claims, authentication time, CSRF secret, and expiry. ID/access tokens are not returned to the browser and are not logged. No database tables, migrations, durable events, biometrics, or media are introduced.

## Threat-model delta

- Callback replay/state/nonce substitution, authorization-code interception, issuer/audience/signature/time validation, JWKS rotation, malicious redirects, fixation, CSRF, origin spoofing, cookie downgrade, log leakage, and revoked/deactivated identities.
- Discovery/JWKS URLs are configuration-controlled; runtime never accepts arbitrary user URLs.
- Production configuration fails closed when HTTPS/cookie/secret requirements are unmet.

## Role/resource matrix

All authenticated subjects receive an identity session only. No application role is inferred from browser input or arbitrary token roles. Health/meta/login/callback remain public as required; session/CSRF require an active session; logout requires the session, trusted origin, and CSRF token.

## Planned tests and exit gates

- Positive PKCE login/callback/session/logout and frontend redirect/expired-session UX.
- Invalid/replayed state, nonce, issuer, audience, signature, `kid`, expiration/time-window, missing code/cookie, revoked session, and unsafe `return_to` denial.
- Cookie flags in development versus TLS environments; session rotation and server-side invalidation.
- CSRF missing/mismatch and untrusted Origin denial.
- JWKS cache refresh/rotation and bounded HTTP timeout/error handling.
- Keycloak discovery smoke using synthetic local configuration; no committed credentials.
- Format, lint, strict types, builds, unit/contract/security/E2E, Compose smoke, dependency/license/secret scans.

## Evidence

Full command: `python scripts/tasks.py verify-sprint --sprint 02`, exit 0 at
2026-10-10T01:02:39.227776Z against `d22eecba070af97f556f206be3a5aac0a12e3bee`.
The implementation is in `d65f3f2`; the final restart regression/evidence binding is in `d22eecb`.
See [measured evidence](evidence/SPRINT_02.json): 38 successful command records,
artifact SHA-256 hashes, image identities, scanner database date, and measured scope.

- Formatting, Ruff/ESLint, strict API/web types, API/web builds and locked dependencies passed.
- API unit/integration tests: 43/43; web unit tests: 4/4; desktop/mobile route E2E: 10/10.
- Health and identity OpenAPI contracts: 1/1 each; frontend-only provenance boundary passed.
- Real local Keycloak PKCE/Redis/browser flows: 2/2, desktop/mobile. Synthetic IdP users were removed in cleanup; credentials were not persisted in test output.
- Redis atomic one-time transaction, concurrent rate limits, TTL, logout, subject revocation and deactivation checks passed.
- Forced API-container replacement with nginx left running passed. Fifty unauthenticated session requests at concurrency five had zero failures; P50 72.07 ms, P95 112.58 ms. These are denial-path laptop measurements, not authenticated workload, media capacity or production SLO evidence.
- Bandit, pip-audit, npm audit and source secret scans: zero findings/known vulnerabilities in the scanned scope.
- Trivy 0.75.0: API, web runtime, web builder, Keycloak, Redis, PostgreSQL and RabbitMQ images each had zero critical/high findings; infrastructure/API/web IaC scans each had zero critical/high failures. No vulnerability suppression or agent risk acceptance.
- License inventory and inspected license notices are in `docs/security/dependency-notices.md`; legal approval is not claimed.
- Desktop/mobile login and desktop landing screenshots were inspected; original visual language remains. See `docs/visual-current/sprint-02-*`.
- No application database schema changes: migration rehearsal is not applicable. Hardened non-root PostgreSQL and RabbitMQ startup/health checks passed separately; existing local database volume retained.

## Failure repair and review

Initial image scans exposed obsolete bundled OS/JavaScript/Go dependencies. Rebuilt
minimal pinned Alpine runtimes, removed unused root-only helpers/modules, and applied
checksum-verified upstream npm dependency patches and a supported Microsoft JDBC
patch (SQL Server is not a supported/tested project database). Exact scope/checksums
are documented in dependency notices. Cold-start testing exposed Java image binding,
shell-healthcheck and startup-budget differences; explicit bind/health/resource settings
were verified with real login. A full verifier subsequently caught nginx retaining an
obsolete API IP after container replacement; Docker DNS re-resolution and an explicit
restart-recovery regression repaired that failure. Windows output encoding was fixed
without removing test output. Affected checks and the complete verifier were rerun.

Authentication supplies identity only; no roles are inferred from IdP/browser claims.
Redis deactivation is an ephemeral safeguard, not the durable university directory;
current durable status and assignment enforcement begins in Sprint 03. Production
requires university IdP integration, TLS, approved credentials and security review.
Remote CI has not been executed/published. Two inherited hook-dependency lint warnings,
the Vite large-chunk warning and a TestClient deprecation warning remain nonblocking.
No model weights, biometric data, training, paid APIs or production deployment were used.

Next: Sprint 03 — Authorization and Institutional Isolation.

