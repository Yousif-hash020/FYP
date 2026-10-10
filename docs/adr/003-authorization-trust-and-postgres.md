# ADR 003 — Durable authorization, tenant anchors and PostgreSQL isolation

Status: implemented; Sprint 03 engineering verification passed at `d4e8947`.

OIDC authenticates an issuer/subject, not application roles. Authorization owns a
SHA-256 fingerprint mapping that identity to one immutable security principal and
institution. Browser headers, token role claims and submitted institution identifiers
never define the trusted context. Multi-institution identities are deliberately not
supported until an explicit reviewed membership-selection contract exists.

Directory (Sprint 04) references these tenant/principal anchors and owns business
metadata, roster and accessibility information. It must not create another identity
authority or directly mutate role persistence. Exams/attempts provide trusted resource
descriptors through explicit ports; until those domains exist, scoped grant requests
fail closed rather than granting over invented UUIDs. Role/scope storage and policy
contracts already support institution/exam/attempt assignments.

Use SQLAlchemy 2.1.4, asyncpg 0.32.0 and Alembic 1.20.0, pinned in the lockfile.
Versions checked against the [official SQLAlchemy release page](https://www.sqlalchemy.org/download.html)
and [Alembic asyncio guidance](https://alembic.sqlalchemy.org/en/latest/cookbook.html#using-asyncio-with-alembic).
The runtime pool is capped at five, with zero overflow, bounded connection/command
timeouts and sanitized unavailable responses. No cached authorization or memory
repository fallback is permitted on database failure.

Composite tenant FKs and explicit tenant predicates accompany forced PostgreSQL RLS.
Transaction-local `np.identity_key` supports only the authenticated identity lookup;
`np.institution_id` is derived from that lookup. Both reset when a transaction ends.
The runtime role is not owner, superuser, role creator, database creator or RLS bypass.
See [PostgreSQL 17 RLS documentation](https://www.postgresql.org/docs/17/ddl-rowsecurity.html).
RLS protects against omitted tenant predicates; it does not protect against arbitrary
SQL execution in a compromised API that can set its own connection context. Injection
prevention, service isolation and independent security review remain essential.

Privileged mutations lock the tenant anchor, then re-read the actor's status and
assignments. This serializes role changes and prevents concurrent removal of all
active administrators. Audit append occurs in the same transaction; failed audit
write rolls the role change back. A database trigger rejects audit UPDATE/DELETE,
including by the operator during ordinary DML. Runtime grants also prohibit them.
DB owner/superuser could still disable triggers or change schema; operational access,
signed external audit anchoring and release review are separate gates.

Migration revisions 0001–0004 introduce only authorization schema. Revision 0003
enforces tenant identity immutability even though limited UPDATE(id) permission is
needed for tenant-row locking. Revision 0002 retains a diagnostic revocation timestamp,
but review identified that timestamps alone depend on distributed clock agreement.
Revision 0004 makes a database generation counter the authorization authority.
Disabling/reactivating increments that counter under the tenant lock; login obtains
the current generation and every identity/resource request compares it with the
session generation. Wall-clock/IdP authentication time never authorize revival.
An old cookie cannot regain access after reactivation, even if never presented while
disabled, Redis restarts or its issuance metadata came from a faster server clock.
Session schema 1.2 is required for provisioned principals: older records lack a
generation and fail closed; users must reauthenticate. Unprovisioned identities may
still sign in only to the identity/access disclosure. No cookie/CSRF secret enters a DB record.

Development operator bootstrap is local-only, explicitly synthetic, serialized and
audited; it refuses an existing institution/subject. No public superadmin route or
self-selected registration role exists. The deployable institutional bootstrap,
directory onboarding, university IdP deactivation events and responsible authority
approval are independent deployment gates, not inferred from this development CLI.

The frontend uses generated OpenAPI types and current server context. It masks
unavailable actions, clears context on refresh failure and shows a signed-in but
unprovisioned state. Its cached role display is not an access-control boundary;
every backend operation independently rechecks current authorization.
