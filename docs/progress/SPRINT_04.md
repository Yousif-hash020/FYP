# Sprint 04 — University Directory and Roster Domain

- Owner: Directory
- Status: PASS
- Dependency: Sprint 03 PASS (`d4e8947`, evidence checkpoint `719a0e3`).

## Goal, ownership and privacy

Implement trusted-tenant institution metadata, student/staff business profiles,
restricted accessibility-support preferences and reusable rosters. Internal IDs
remain opaque UUIDs; student/staff references never identify rooms or audit objects.
OIDC subjects are accepted only by an authorized administrator for controlled
onboarding, fingerprinted by Authorization, never returned or logged. Profile kind
is not a role: role grants remain a separate privileged, audited operation.
Development uses synthetic identities/data only; real directory onboarding requires
university authorization.

Authorization remains the only tenant/identity/status/role authority. Its explicit
authorized unit-of-work port exposes a scoped SQLAlchemy transaction to infrastructure
adapters so Directory writes and Authorization provisioning/audit are atomic. Directory
queries only its own tables and calls public provisioning/status/audit methods; no
cross-domain persistence imports. Shared ORM metadata is infrastructure, not a domain
permission shortcut. All writes acquire the existing tenant lock and recheck current
actor privileges. No background work is triggered, so an outbox is not needed yet.

## API and visibility

- `GET /api/v1/directory/institution`: minimal own-tenant metadata; `PUT` creates or
  updates it with an expected revision, university-admin only. Tenant anchors cannot
  be created/deleted through Directory; institution deletion with principals is refused.
- `GET/POST /directory/people`, `GET/PATCH/DELETE /directory/people/{id}`:
  administrator CRUD/search/pagination; an authenticated owner may read only their
  own record. Delete means archive plus durable identity deactivation, not erasure.
  Bounded name/reference fields, optimistic revision checks, no password/email collection.
- `GET/PUT /directory/people/{id}/support`: separate restricted DTO; owner/admin read,
  admin writes; no diagnoses or free-text medical notes, never included in list/import.
- `GET/POST /directory/rosters`, `GET/PATCH/DELETE /directory/rosters/{id}` and
  `PUT/DELETE /directory/rosters/{id}/members/{person_id}`: admin-only student roster,
  current same-tenant profiles, duplicate-safe membership and versioned archive.
- `POST /directory/imports`: JSON-wrapped bounded CSV (no multipart/temp files),
  exact header, strict row validation, at most 50 rows and 48,000 UTF-8 bytes.
  UUID idempotency key plus payload hash; same key/data returns original result;
  changed payload, duplicate references/subjects or invalid rows roll back entirely.
  No raw CSV/name/reference in audit or error output. Imports never assign roles.

Student/staff admin pages retain the current glass/chamfer styling but replace legacy
password/bearer-token API forms with generated typed cookie/CSRF adapters, paginated
directory CRUD and import feedback. A same-style institution/roster view is added.
Only university administrators see these navigation actions. Support metadata is
shown only in the separately authorized detail action, never list cards.

## Tables, migration and rollback

Migration 0005: directory institutions (reference immutable tenant anchor), people
(composite FK to security principal), support preferences (composite person FK),
rosters/members (composite tenant FKs), import receipts (hash/count/opaque IDs only).
Forced RLS, uniqueness, kind/status/revision checks and restricted runtime grants.
No physical principal deletion. Downgrade is rehearsed in a disposable database,
not asserted to preserve data; operator backup is required before real destructive
rollback. Runtime cannot change DDL/audit or create tenant anchors.

## Threat delta and planned gates

Cross-role/tenant/student denial for every route; forged institution/role/PII fields;
stale role/status; CSRF/Origin and mutation quotas; duplicate/concurrent/replayed
imports, malformed quoting/headers/encoding, formula/control-character input and
oversize payloads; whole-batch/audit failure rollback; inaccessible support fields;
optimistic update races, archived roster/member eligibility; scoped pooled RLS and
database-outage denial. Unit/contract/real PostgreSQL tests, affected browser flows,
desktop/mobile visual inspection, measured bounded directory reads/imports, full
regression/build/security/license/image gates and migration rehearsal are required.

Institutional PII/support governance, retention and approved real-data onboarding
remain external. No biometrics, exams, media or AI features belong to this sprint.

## Interim repair record (not PASS evidence)

- Malformed-input tests initially generated enormous parameter IDs, causing Windows
  fixture setup errors. Short bounded test IDs repaired the harness without removing
  the oversized/Unicode/formula cases; API unit suite reran 158/158 successfully.
- A mypy failure found one variable reused as both SQL connection and ORM session.
  Distinct variable names repaired it; strict type checking passed.
- First actual browser/API run: 31 PostgreSQL tests passed; the browser wrapper
  failed because the subject field's helper text expanded its accessible name.
  Add an explicit short label and associated description. Two student-denial browser
  tests passed, but the two CRUD flows must rerun. No sprint PASS or advancement.
- Vitest initially collected the new Playwright directory suite as unit tests.
  Route it to its mandatory PostgreSQL/browser gate instead, as with the existing
  E2E/identity suites; no browser tests are skipped. Unit adapters passed 18 tests
  in that failed harness run and must rerun after the correction.
- Visual review caught a support-save/close race: dismissing while the save was
  pending could reopen the panel after its response. Close is now disabled while
  busy and the actual browser test asserts the panel stays closed. Screenshots
  reset the existing layout's scroll container rather than capturing an unrelated
  scrolled viewport. A Vite config lint failure was repaired by explicitly importing
  Node's environment interface; no lint suppression was added.

## Verified engineering evidence

Full verifier `python scripts/tasks.py verify-sprint --sprint 04` exited 0 at
2026-10-10T15:33:17.123531Z on `4e27c990e2ccdd93a8f5a9f6e67ab9546c4160a4`.
`docs/progress/evidence/SPRINT_04.json` records 46 successful commands, JUnit
counts, report hashes, image IDs and immutable local artifact archive paths.

- Format, lint, strict types, API/web builds, generated OpenAPI drift and source
  provenance passed; persistence-boundary AST regression passed.
- API unit 159/159; frontend unit 18/18; real PostgreSQL integration 32/32
  (including the browser wrapper); directory browser 6/6; route/auth browser 16/16;
  independent real Keycloak PKCE browser 2/2. No skipped tests in these suites.
- Disposable migration upgrade/downgrade/upgrade 0001–0005 passed. RLS, pooled
  isolation, tenant/role/owner denial, stale roles/status, CSRF, optimistic races,
  duplicate/concurrent/replayed imports, audit-failure rollback and runtime grants
  were exercised. Rehearsal is not a backup/restore or data-preserving downgrade.
- Bandit, pip/npm vulnerability and secret scans passed with zero findings;
  seven images and three IaC scopes had zero critical/high blocking findings.
  License inventory: 72 Python and 408 JavaScript packages; institutional legal
  deployment review remains pending.
- Fifty synthetic audited directory ASGI reads, concurrency 5, two DB connections:
  zero failures, P50 79.23 ms, P95 90.14 ms. Atomic synthetic 50-row import:
  453.16 ms. Network latency excluded; production capacity is not evaluated.
- Redis/session recovery and proxy recovery after API recreation passed;
  50 unauthenticated proxy requests had zero failures (P50 24.98/P95 44.23 ms).
- Four latest synthetic desktop/mobile students/roster screenshots reviewed:
  existing black/glass/chamfer design retained, no horizontal overflow or secret data.

Affected files include Directory contracts/repository/router/models/parser,
Authorization public provisioning/audit ports, migration 0005/runtime grants,
typed frontend services/views, actual browser integration, tests and task/evidence
automation. ADR 004 records the shared transaction and restricted PII decisions.

No real university data, models, GPU training, paid services or production deployment.
All model weights remain missing. Real IdP provisioning, privacy/support governance,
encryption/backup acceptance, independent security review and production authorization
remain external release gates. Proceed to Sprint 05; no deployment readiness claimed.
