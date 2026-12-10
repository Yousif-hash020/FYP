# Directory development and rollback

Local synthetic data only. Never import a real university roster or IdP subject without
institutional approval. `.env` and its database/operator/session secrets remain ignored.

```powershell
python scripts/tasks.py dev
```

An operator must first use the explicitly synthetic authorization bootstrap documented
in `authorization-development.md`, then sign in as that local administrator. Open
Students, Staff Directory or Institution & Rosters in the preserved frontend. A profile
does not grant roles: use the separate Institutional Access administration form after
checking the intended role and target's opaque ID. Staff category is not an invigilator
assignment; rosters are not exam enrollment.

CSV header: `external_subject,kind,display_name,reference`; kind `student` or `staff`.
Use only generated synthetic subjects, synthetic names and uppercase references.
Maximum 50 rows and 48,000 UTF-8 bytes. No passwords/emails/diagnoses/support/roles.
The UI retains an import UUID when retrying unchanged content; editing content creates
a new UUID. `IDEMPOTENCY_CONFLICT` means refresh/reconcile, never silently overwrite.
Duplicate subject/profile/reference returns a generic conflict and rolls back the
entire batch. No CSV is stored on disk. Do not put IdP subjects in URLs or log output.

`REVISION_CONFLICT`: another update occurred; refresh/review before retrying. Archive
disables identity and removes roster membership, preserving historical records; it is
not permanent erasure. Do not reactivate an archived person through identity status
alone and presume exam eligibility; Directory remains archived. Support is restricted
to separate owner/admin endpoints; never add it to lists, exports or general telemetry.

```powershell
uv run --project apps/api python scripts/authorization_integration.py
python scripts/tasks.py verify-sprint --sprint 04
python scripts/capture_evidence.py --sprint 04
python scripts/tasks.py test-load
```

The integration command creates only a newly generated synthetic database, rehearses
migrations up/down/up, executes PostgreSQL and real browser/API tests with ephemeral
trusted-session fixtures (not an OIDC claim), then drops exactly that disposable DB.
No application volume is deleted. Browser/API fixture ports: 4175/8010 on loopback;
occupied ports fail rather than reusing an unrelated server. Real Keycloak login is
checked separately in the full smoke gate. Traces/video/screenshots that could contain
session secrets are disabled; selected committed screenshots use synthetic content.

`test-load` starts only local PostgreSQL and selects the measured authorization and
directory reads/bounded import cases in a newly created disposable database. It
keeps PostgreSQL running for development, removes only that disposable test database
and reports actual local measurements; it does not establish university capacity.

Migration 0005 owns only Directory tables. Destructive downgrade removes profiles,
support, rosters and receipts; it does not reverse already committed authorization
principals, session revocations or append-only audit. Never claim data-preserving
rollback. Take an approved encrypted backup before any real destructive migration;
prefer rollback of application code with schema compatibility or operator-reviewed
restore/reconciliation. The local migration scripts refuse deployed environments.

Evidence capture archives reports/logs under ignored `artifacts/evidence/SPRINT_04/<sha>`
and commits hashes/relative references in the progress record. Preserve those local
artifacts; do not overwrite prior revision evidence. Production privacy/legal approval,
IdP provisioning, backup/storage encryption and independent review remain external.
