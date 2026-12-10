# Authorization development and rollback

Synthetic identities only. Sprints 01–02 are passed; Sprint 03 is not passed until
its full verifier, review and evidence checkpoint are complete.

```powershell
python scripts/generate_dev_env.py
docker compose --env-file .env -f infrastructure/compose/compose.yml --profile infra up -d --wait postgres
uv run --project apps/api python scripts/database_setup.py
uv run --project apps/api python scripts/authorization_integration.py
python scripts/tasks.py verify-sprint --sprint 03
```

The setup connects only to loopback using ignored disposable operator credentials,
applies migrations and creates/updates the fixed `neuroproctor_app` runtime role
with an independently generated credential. The API receives only that limited role;
operator credentials are not placed in its environment. No public provisioning route
exists before the directory domain. Do not run a generic migration with a production DSN.

To bootstrap the first administrator for a newly created **synthetic local Keycloak**
user, obtain that user's opaque UUID from the local operator console and explicitly run:

```powershell
uv run --project apps/api python scripts/authorization_bootstrap.py --synthetic --subject SYNTHETIC_KEYCLOAK_USER_UUID
```

This creates a new synthetic institution anchor and auditable first role. It refuses
an existing institution, even if its last admin was removed through operator error;
such recovery requires reviewed operator action, not bypassing the invariant. Do not
bootstrap a real university user. Directory onboarding becomes available in Sprint 04.

Rehearsal uses a uniquely generated `np_authz_test_<uuid>` database, tests upgrade →
downgrade → upgrade and real API/RLS boundaries, and drops **only that new synthetic
database** in cleanup. Existing application DB/volumes are never removed. Failures
in migration/connection tooling suppress raw driver errors to prevent DSN disclosure.
Use local health/connection diagnostics; never paste `.env` or unredacted DB errors.

Rollback: stop local API first; use the previous checkpoint and a tested backup if
application data must be retained. The disposable `downgrade base` rehearsal proves
DDL reversibility, not preservation of role/audit records. Never downgrade a populated
university schema to erase audit. New schema 1.2 session generations must not be silently
downgraded; invalidate sessions and require new sign-in during any rollback.

Production remains blocked on approved tenancy/onboarding policy, institution IdP
integration, TLS, operational DB credentials/network isolation, reviewed migration
and backup/restore plan, independent security/privacy review and deployment approval.
Institutional scoping does not demonstrate legal or ASVS certification.
