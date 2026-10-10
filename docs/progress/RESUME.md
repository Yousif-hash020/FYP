# Resume state

Sprints 01–03 passed. Sprint 03 full verification completed at
2026-10-10T14:53:20.595430Z against `d4e8947ea03a1efc627cf91128b69958381adc70`;
45 successful command records and hashed reports are in
`docs/progress/evidence/SPRINT_03.json`. The earlier mixed-revision diagnostic run
is not accepted evidence. Continue automatically with Sprint 04 design and
implementation, then its complete engineering/security gates before advancing.
Sprint 04 is IN_PROGRESS on `codex/sprint-04-directory`: directory schema 0005,
authorized atomic onboarding/audit ports, CRUD/support/roster/import APIs and typed
frontend views are implemented. API unit tests 159 (including an AST persistence
boundary check) and frontend unit tests 18 passed; targeted migration/real
PostgreSQL suite 32 and actual browser/API checks 6 passed. Visual review caught
and repaired a support-save/close race; its browser regression passed. Run the
complete verifier on a committed stable revision. Do not advance Sprint 05.

```powershell
git status --short --branch
Get-Content docs/progress/sprint-status.json
Get-Content docs/progress/SPRINT_03.md
Get-Content docs/progress/SPRINT_04.md
uv run --project apps/api python scripts/authorization_integration.py
# After committing implementation:
python scripts/tasks.py verify-sprint --sprint 04
```

The ignored `.env` contains generated disposable local credentials. Never commit or reuse it outside local development.

Docker is available. The final identity smoke stopped its containers without deleting
database volumes. Trivy is installed under ignored `artifacts/tools/trivy/bin`;
its vulnerability databases are cached locally. Real model weights, university IdP
credentials, university data/policy approvals, independent reviews and production
authorization remain absent. They do not block scoped software engineering.

