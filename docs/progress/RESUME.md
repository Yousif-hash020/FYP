# Resume state

Sprints 01 and 02 passed. Sprint 02's full verifier completed on
2026-10-10T01:02:39.227776Z against `d22eecba070af97f556f206be3a5aac0a12e3bee`;
its hashed evidence is in `docs/progress/evidence/SPRINT_02.json`.
Continue Sprint 03 authorization after its design record; do not request routine approval.
Sprint 03 implementation is underway on `codex/sprint-03-authorization`.
Initial implementation checkpoint: `f2bfe4f`. A diagnostic full verifier finished
at 2026-10-10T14:44:59Z, but code changed during that run: do not capture it as
Sprint 03 PASS evidence. Clock-independent database session generations replace
timestamp authority in migration 0004. Targeted API tests (110) and disposable
PostgreSQL tests (17, including migration rehearsal) passed for this repair.
The verifier now refuses dirty or changing implementation revisions. Commit the
repair, then run the complete verifier again on that fixed revision; do not
advance Sprint 04 before its evidence is captured. Desktop/mobile access screens
were visually inspected; no frontend redesign was introduced.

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

