# NeuroProctor Enterprise

NeuroProctor Enterprise is a privacy-conscious, self-hostable remote examination monitoring platform under staged development. AI outputs are observations for human review, never proof of misconduct and never an automatic sanction.

The controlling plan is [`MASTER_CODEX_PROMPT.md`](MASTER_CODEX_PROMPT.md). Development uses synthetic data only. Production use, real biometric data, external model weights, university integrations, and deployment all require their documented approvals.

## Local development

Prerequisites: Node.js 24+, Python 3.12+, `uv`, and Docker Desktop/Engine with Compose v2.

```powershell
python scripts/tasks.py bootstrap
python scripts/generate_dev_env.py
# Install checksum-verified Trivy 0.75.0 (identity development runbook).
python scripts/tasks.py test-all
python scripts/tasks.py dev
```

GNU Make users can use the matching `make` targets. Run `python scripts/generate_dev_env.py` to create or update the ignored `.env` with disposable local credentials. The Compose development stack includes a no-user Keycloak realm; create synthetic local users through its admin console as described in `docs/runbooks/identity-development.md`. Never use real university accounts or data in development.

Services:

- Web: `http://localhost:5173`
- API: `http://localhost:8000`
- API docs (development only): `http://localhost:8000/docs`
- Keycloak (development only): `http://localhost:8081`

See [`docs/progress/RESUME.md`](docs/progress/RESUME.md) for current gate status and exact continuation steps.

The local identity profile uses disposable credentials and must never be deployed as-is. Dependency/container notices and outstanding institutional license review are recorded in [`docs/security/dependency-notices.md`](docs/security/dependency-notices.md).

Authorization uses a separate limited PostgreSQL runtime role; `dev` applies local
migrations before starting only the currently needed services (not RabbitMQ).
Signing in does not assign a role. Unprovisioned identities see an access disclosure;
synthetic-only administrator bootstrap and migration/rollback instructions are in
[`authorization-development.md`](docs/runbooks/authorization-development.md).

The directory includes institution metadata, student/staff profiles, restricted
support preferences, rosters and bounded atomic CSV imports. Existing admin pages
use typed cookie/CSRF adapters; profiles and rosters never grant roles. See
[`directory-development.md`](docs/runbooks/directory-development.md) for synthetic
onboarding, visibility, import replay and non-data-preserving rollback boundaries.

Exam management at `/app/sessions` provides UTC schedules, course/tools, immutable
monitoring-policy versions, eligible enrollment and explicit invigilator assignment.
The server authorizes publication; assigned invigilators get read-only views.
See [`exams-development.md`](docs/runbooks/exams-development.md). Flags describe
future disclosed capture, not implemented monitoring; missing models stay explicit.
Original fonts are self-hosted with notices at `/THIRD_PARTY_FONTS.txt`.

Attempt check-in at `/app/attempts` uses current enrollment/assignment, server UTC,
exact-policy acknowledgement, supervised alternatives and same-attempt recovery.
Single session/device leases prevent silent takeover; network loss is uncertain,
not misconduct. READY is not identity verification; inference remains absent.
See [`attempts-development.md`](docs/runbooks/attempts-development.md).

Sprint 07 media engineering passed its complete local gates: private self-hosted SFU/TURN,
cookie-authorized signaling, opaque isolated rooms, restricted source/role grants,
current-access revocation and an independent durable cleanup guard. No browser
URL bearer tokens. Physical-device permissions/UI belong to Sprint 08; recording
and inference are not implemented. Consult [`media-development.md`](docs/runbooks/media-development.md)
and the progress ledger for exact evidence and limitations. Local synthetic two-student
measurements do not establish university network readiness or 30-stream capacity.

