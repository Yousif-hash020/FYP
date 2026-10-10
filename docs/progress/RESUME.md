# Resume state

Sprints 01–04 passed. Sprint 04 full verification completed at
2026-10-10T15:33:17.123531Z against `4e27c990e2ccdd93a8f5a9f6e67ab9546c4160a4`.
46 successful commands and hashed immutable local artifact archives are recorded in
`docs/progress/evidence/SPRINT_04.json`. API 159, frontend 18, PostgreSQL 32,
actual directory browser 6, route/auth browser 16, real Keycloak 2 passed.
Four desktop/mobile directory screenshots were inspected. No source changed during
the accepted verifier. Continue automatically with Sprint 05 design and implementation,
then full engineering/security gates. No production/model validation is claimed.

Sprint 05 IN_PROGRESS on `codex/sprint-05-exams`: schedules, immutable policy
versions, enrollment/assignment, typed Directory eligibility and real scope resolver,
server publication, migrations 0006/runtime grants and typed existing Sessions UI
are implemented. Targeted units: API 194 and frontend 24 passed. Real PG 52 and
directory/exam browser 6 each passed after self-hosting original font families to
remove a failing Google Fonts network dependency. Scoped-admin, exact student scope,
roster bounds, RLS and audit rollback passed. Builds/contracts and security checks
passed; local measured load 4/4 passed (not capacity). Final selection-offset repair
is covered by the upcoming full clean-revision regression. No Sprint 05 PASS yet.
Create the implementation checkpoint, then run the complete stable-revision
`verify-sprint --sprint 05` before advancing Sprint 06. Raw reports from diagnostics
are not accepted sprint evidence; Sprint 04 archives remain immutable.

```powershell
git status --short --branch
Get-Content docs/progress/sprint-status.json
Get-Content docs/progress/SPRINT_03.md
Get-Content docs/progress/SPRINT_04.md
uv run --project apps/api python scripts/authorization_integration.py
# After committing implementation:
python scripts/tasks.py verify-sprint --sprint 05
```

The ignored `.env` contains generated disposable local credentials. Never commit or reuse it outside local development.

Docker is available. The final identity smoke stopped its containers without deleting
database volumes. Trivy is installed under ignored `artifacts/tools/trivy/bin`;
its vulnerability databases are cached locally. Real model weights, university IdP
credentials, university data/policy approvals, independent reviews and production
authorization remain absent. They do not block scoped software engineering.

