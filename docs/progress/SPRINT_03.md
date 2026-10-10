# Sprint 03 — Authorization and Institutional Isolation

- Owner: Authorization
- Status: IN_PROGRESS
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

SQLAlchemy 2.1, async PostgreSQL, Alembic revisions 0001–0003. Composite tenant foreign keys
prevent mixed-institution role assignments; unique subject fingerprint mapping; scope
shape and role checks; timezone-aware timestamps. Runtime role cannot perform DDL,
read secrets or update/delete audit events. Migration and local operator bootstrap use
separate credentials; bootstrap only in development/test and only when the institution
has no administrator. Tenant-scoped repository queries and transaction-local PostgreSQL
RLS are defense in depth; scoped pooled connections must be tested for context leakage.
No database credential or real user is committed. No real biometric data or media.

Audit is committed atomically with privileged mutations. Transaction serialization
protects current privileges and last-admin races. A durable revocation watermark and
server-issued session time also prevent cookie revival after account reactivation.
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

## Risks and pending evidence

Implementation and measured gates pending. Institutional onboarding approval and real
IdP deactivation integration remain external. No production readiness is claimed.

