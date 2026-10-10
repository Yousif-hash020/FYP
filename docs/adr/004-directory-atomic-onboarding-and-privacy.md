# ADR 004 — Atomic directory onboarding and restricted support data

Status: accepted and implemented; Sprint 04 engineering PASS at `4e27c990`,
2026-10-10T15:33:17.123531Z. Hashed evidence: `docs/progress/evidence/SPRINT_04.json`.

Authorization owns tenant anchors, identity fingerprints, status, sessions, roles and
security audit. Directory owns names, opaque-principal-linked student/staff references,
support preferences, roster membership and controlled import receipts. Neither profile
kind nor roster membership grants a role or enrolls an exam.

Use an explicit authorized unit-of-work infrastructure port: Authorization derives
tenant context, revalidates current status/generation/roles, applies transaction-local
RLS and locks the tenant for mutations. It exposes a scoped SQLAlchemy session to
Directory's adapter, plus public provisioning/status/audit methods. Directory queries
only its own persistence; Authorization queries its own. This documented shared
transaction avoids a split commit leaving an orphan principal or an unaudited profile.
The common ORM Base is metadata registration only, not business authority. Production
code cannot directly import another domain's row models to read/write its data.

Onboarding derives issuer from the authenticated administrator's session; only a
bounded printable IdP subject is submitted. Authorization fingerprints it, links an
existing active same-tenant principal without changing roles or provisions a new
principal with no roles. Cross-tenant identity collisions return a generic conflict,
never the existing person's identity. Runtime gains principal INSERT under RLS for
this privileged port; it still cannot create tenants, perform DDL, delete profiles,
or mutate audit. This extends Sprint 03's grants deliberately, not a public bootstrap.

Strict JSON DTOs reject institution, role, password, email and support mass assignment.
References are institution-unique uppercase bounded strings, distinct from internal
UUIDs. Read visibility is admin list/manage, owner minimal detail, admin/owner separate
support detail. Two support booleans suffice; no medical diagnoses/free text. PII list,
detail and support reads are audited with opaque IDs/actions only. Database values
are not claimed encrypted at rest on this developer laptop; institutional storage,
backup encryption and privacy acceptance remain release gates.

CSV is a bounded JSON-wrapped UTF-8 string rather than arbitrary filesystem/multipart
input. Exact headers, strict quoting/field/kind validation, no controls/bidi or formula
prefixes, 48 KB and 50-row limits, no raw CSV persistence or echo. Receipt stores a
payload hash/count/opaque result IDs. Tenant serialization plus a tenant/key unique
constraint makes retry/concurrent replay safe; changed data under one key conflicts.
Any row/uniqueness/audit failure rolls back all principal/profile/receipt changes.

Profile and roster updates use expected revision checks; membership changes advance
roster revision and duplicate PUT/DELETE is safe. Profile archive deactivates identity
with the durable session generation and removes roster membership atomically. It is
not erasure and does not remove audit/history. Authorization-only deactivation can
leave roster references; future exam eligibility must recheck current principal and
profile state, not presume membership implies active access. Removing a disabled
member is allowed. Last-active-admin protection applies to profile archive as well.

Institution metadata references an existing tenant; Directory cannot create/delete
security anchors, and institution DELETE fails while principals exist. Broader
institution decommissioning/retention is Governance's responsibility. The external
university provisioning, IdP deactivation integration and approved real PII onboarding
remain unapproved; this local sandbox uses only synthetic identities.

Actual directory browser integration uses injected trusted synthetic server sessions
and a real loopback API/PostgreSQL; it does not claim OIDC provisioning end-to-end.
The existing independent real Keycloak PKCE test remains mandatory. No model weights,
training, paid cloud, real students or production deployment are required or used.
