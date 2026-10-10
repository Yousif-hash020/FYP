# Resume state

Sprints 01–05 PASS. Sprint 05 full verifier exited 0 at
2026-10-10T17:10:52.108024Z on unchanged implementation revision
`47b5a3984f32d06cecb5d3f4f9200e57b01a4a18`; 47 successful commands, hashes,
image IDs and immutable local archives in `docs/progress/evidence/SPRINT_05.json`.
API units 194, web units 24, real PG 54, actual directory/Exams browser 6 each,
route/auth browser 16 and independent real Keycloak browser 2 passed. Migrations
0001–0006 up/down/up, seven images and three IaC critical/high scans passed.
Latest Exams/access/directory visuals inspected; same original self-hosted fonts.
Previous failed `cf05f5b` run and diagnostic failures remain documented, not PASS.

Checkpoint this evidence, then automatically begin Sprint 06 design/implementation:
Attempts/check-in lifecycle, server clock, acknowledgement of effective versioned
policy, same-attempt rejoin, explicit disconnected/interrupted states, supervised
alternative/assigned oversight, atomic audit and documented concurrent-device policy.
Do not skip its full engineering/security/browser/migration gates. No media or AI
has been implemented yet. No model weights imported/trained, no quality/capacity or
production readiness asserted; all external university release gates remain open.

```powershell
git status --short --branch
Get-Content docs/progress/sprint-status.json
Get-Content docs/progress/SPRINT_05.md
# After Sprint 06 implementation checkpoint and verifier support exist:
python scripts/tasks.py verify-sprint --sprint 06
```

Docker is available. Containers stopped without deleting persistent database volumes.
The ignored `.env` contains disposable local secrets; never commit/reuse them.
Trivy is installed under ignored `artifacts/tools/trivy/bin`; vulnerability databases
are cached locally. Only synthetic data is authorized. Real model licenses/weights,
approved datasets, university IdP/SIS/LMS access, privacy/monitoring/support approval,
independent security acceptance, measured authorized deployment hardware/network,
encrypted storage/backup acceptance and explicit production authorization are absent.
These do not block currently scoped software engineering.
