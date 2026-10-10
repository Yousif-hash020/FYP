# Resume state

Sprints 01 and 02 passed. Sprint 02's full verifier completed on
2026-10-10T01:02:39.227776Z against `d22eecba070af97f556f206be3a5aac0a12e3bee`;
its hashed evidence is in `docs/progress/evidence/SPRINT_02.json`.
Continue Sprint 03 authorization after its design record; do not request routine approval.
Sprint 03 implementation is underway on `codex/sprint-03-authorization`. Initial
PostgreSQL integration (11 tests and migration rehearsal) and 104 API unit tests
passed before further watermark/outage/load coverage was added. Those additions
must be rerun; these interim counts are not a Sprint 03 PASS. OpenAPI/TS schema
generation, typed adapters and access-status UI are implemented. Current full
verification is pending; inspect command logs and do not advance Sprint 04 yet.

```powershell
git status --short --branch
Get-Content docs/progress/sprint-status.json
Get-Content docs/progress/SPRINT_03.md
python scripts/tasks.py verify-sprint --sprint 03
```

The ignored `.env` contains generated disposable local credentials. Never commit or reuse it outside local development.

Docker is available. The final identity smoke stopped its containers without deleting
database volumes. Trivy is installed under ignored `artifacts/tools/trivy/bin`;
its vulnerability databases are cached locally. Real model weights, university IdP
credentials, university data/policy approvals, independent reviews and production
authorization remain absent. They do not block scoped software engineering.

