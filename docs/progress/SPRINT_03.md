# Sprint 03 — Authorization and Institutional Isolation

- Owner: Authorization
- Status: PASS
- Started: 2026-10-10T01:06:00Z
- Dependency: Sprint 02 PASS (`d22eecb`, evidence checkpoint `bd2f29f`).

## Goal and bounded design

Centralize default-deny authorization using authenticated issuer/subject, current
durable principal status, trusted institution mapping, role and scope assignments,
resource ownership and lifecycle. IdP role claims and browser institution/role fields
are never authoritative. Directory business records remain Sprint 04's responsibility.

Authorization owns immutable tenant anchors, identity-to-tenant security principals,
role assignments and append-only security audit events. A principal has one trusted
institution; supporting multiple memberships later requires an explicit reviewed
context-selection design, not trusting a request header. Directory will reference
these anchors rather than maintaining a competing tenancy map.

## Contracts and frontend

- `GET /api/v1/authorization/context`: active principal and current assignments,
  or explicit not-provisioned/disabled/unavailable denial.
- `GET /api/v1/authorization/principals/{id}`: own minimal security principal,
  or same-institution university administrator; never another student's record.
- `GET /api/v1/authorization/assignments`: own assignments; same-tenant admin may
  filter a principal. Bounded pagination; no cross-tenant object oracle.
- `POST /api/v1/authorization/assignments`: only same-tenant university admin,
  current enabled target, strict role/scope DTO, CSRF/Origin and transactional audit.
- `DELETE /api/v1/authorization/assignments/{id}`: same admin, revocation with
  last-active-administrator protection and audit; removed privileges deny immediately.
- `PATCH /api/v1/authorization/principals/{id}/status`: same admin, enabled/disabled,
  last-admin protection and durable denial on every institutional resource request.
- `GET /api/v1/authorization/audit`: same-tenant university admin, paginated minimal
  security records (no issuer subject/email/token or credentials).
- Typed frontend authorization adapter; role-aware protected routes/sidebar and a
  minimal access-status view using the existing styling. Unconfigured users cannot
  operate legacy protected screens; no fake roles in the frontend.

## Roles, scope and policy

Roles: `student`, `invigilator`, `reviewer`, `exam_admin`, `university_admin`.
University administration requires institution scope. Other roles may have institution,
exam or attempt scope, but media/review actions require exact relevant assignment and
current domain lifecycle, not a broad role alone. Until their owning domains exist,
exam/attempt grant requests fail `SCOPE_NOT_AVAILABLE`; model/policy contracts support
those scopes and cannot treat invented UUIDs as valid domain resources. Owner/student checks never grant
administrative capabilities. Service identities are a separate later private API trust
boundary, never a browser-selectable sixth role. No public check arbitrary resource
endpoint is introduced; future domain owners supply trusted resource descriptors.

## Database, migration and privacy

SQLAlchemy 2.1, async PostgreSQL, Alembic revisions 0001–0004. Composite tenant foreign keys
prevent mixed-institution role assignments; unique subject fingerprint mapping; scope
shape and role checks; timezone-aware timestamps. Runtime role cannot perform DDL,
read secrets or update/delete audit events. Migration and local operator bootstrap use
separate credentials; bootstrap only in development/test and only when the institution
has no administrator. Tenant-scoped repository queries and transaction-local PostgreSQL
RLS are defense in depth; scoped pooled connections must be tested for context leakage.
No database credential or real user is committed. No real biometric data or media.

Audit is committed atomically with privileged mutations. Transaction serialization
protects current privileges and last-admin races. A durable generation counter
prevents cookie revival after account reactivation, independently of server clocks.
Identity sessions validate current durable status; database failure denies rather
than using cached privileges. No asynchronous domain job yet,
so transactional outbox is not applicable. Downgrade intentionally removes only this
new module schema in a disposable rehearsal; never run against production by default.

## Threat delta and gate plan

- Unit matrix: every role/action, owner mismatch, tenant mismatch, absent/stale/disabled
  principal, removed assignment, incorrect scope and terminal lifecycle.
- API positives and negatives for every protected route: raw role escalation,
  cross-student/tenant UUIDs, strict DTO mass assignment, CSRF and untrusted Origin.
- Real disposable PostgreSQL integration: upgrade/downgrade/upgrade, composite FK,
  RLS no-context and pool-reuse isolation, audit immutability and mutation rollback,
  concurrent last-admin removal, role revocation and database outage fail closed.
- Synthetic browser context/role UX and existing login regression; desktop/mobile
  snapshots and manual inspection. Real local IdP login remains regression coverage.
- Measured authorization denial/read concurrency on laptop, not production capacity.
- Complete format/lint/type/build/unit/contract/security/E2E/Compose/image gates,
  dependency/secret/license scan, checkpoint/evidence before Sprint 04.

## Evidence and remaining risks

`python scripts/tasks.py verify-sprint --sprint 03` exited 0 at
2026-10-10T14:53:20.595430Z against `d4e8947ea03a1efc627cf91128b69958381adc70`.
[Hashed evidence](evidence/SPRINT_03.json) binds 45 successful command records,
test reports, container IDs and scanner database metadata to that revision.

- Formatting, Ruff/ESLint, strict API/web types and both builds passed.
- API unit tests: 110/110; frontend unit tests: 12/12; route/authorization
  desktop/mobile E2E: 16/16. Health, identity and authorization OpenAPI contracts
  passed; generated TypeScript drift check and frontend-only provenance passed.
- Disposable PostgreSQL: 17/17 integration tests and migration
  upgrade/downgrade/upgrade passed. Every authorization route has authentication
  and relevant cross-role/student/tenant negatives; removed privileges, last-admin
  races, RLS pool reuse, audit rollback, outage and generation revocation passed.
- Real local Keycloak PKCE desktop/mobile flows: 2/2; Redis expiry/revocation and
  API-container replacement behind the existing nginx proxy passed. Synthetic
  IdP fixtures and only the newly created disposable test database were removed;
  application database volumes were retained.
- Authenticated ASGI/real PostgreSQL read measurement: 50 requests, concurrency 5,
  pool 2, zero failures, P50 53.07 ms, P95 115.24 ms. Network latency excluded.
  Proxy denial measurement: 50 requests, concurrency 5, zero failures,
  P50 22.07 ms, P95 38.49 ms. Neither establishes production capacity or SLOs.
- Bandit, pip-audit, npm audit and secret scan: zero findings in scanned scope;
  7 image scans and 3 IaC scans: zero critical/high findings, no suppressions.
  Inventory: 72 Python / 408 JavaScript license entries; legal release review pending.
- Desktop/mobile access snapshots inspected; existing glass/chamfer visual language
  retained. Inherited hook warnings, Vite chunk-size warning and TestClient
  deprecation are nonblocking and remain disclosed. Remote CI not executed/published.

Implemented files: API authorization/identity/common modules and migrations 0001–0004;
unit and database integration tests; typed OpenAPI/frontend adapters, access view,
role-aware routes/navigation; database/bootstrap/verification scripts; ADR 003,
threat/compliance/runbook/progress and screenshot records.

Institutional onboarding approval and real IdP deactivation integration remain
external. Exam/attempt scope resolution awaits its owning domains and fails closed
in the meantime. No model weights, real biometric data, paid APIs or production
deployment were used. Production authorization remains absent.

## Repair record and review

Initial implementation checkpoint: `f2bfe4f`. Review found a distributed-clock
dependency in timestamp-only session revocation. Migration 0004 and session schema
1.2 bind cookies to a database generation counter instead; regression includes a
cookie with deliberately far-future issuance metadata and reactivation without
presenting the disabled cookie. The diagnostic full run completed at
2026-10-10T14:44:59Z, but implementation changed during it, so it is not accepted
as Sprint 03 evidence. Repair checkpoint `d4e8947` passed the complete verifier.
The verifier now rejects dirty or changing source revisions and journals the
revision at command start.

Earlier targeted failures were repaired rather than suppressed: PostgreSQL role
password formatting now gives its bind an explicit text type, immutable tenant IDs
are enforced by a trigger despite row-lock permissions, and test package boundaries
avoid duplicate mypy module identities. Real database audit-failure tests verify
rollback, not a mocked success. Error responses withhold raw database details;
audit records contain opaque identifiers and actions, not identity claims or CSV/PII.
RLS context is transaction-local and tested on reused pooled connections. No CVE
ignore rules, authorization bypasses, real students, trained weights or production
deployment were introduced.

Next: Sprint 04 — University Directory and Roster Domain.

