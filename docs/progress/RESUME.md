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

Sprint 05 evidence checkpoint is `132719dade11912b118ea143c32a2fb7dad9f1ae`.
Sprint 06 is IN_PROGRESS on `codex/sprint-06-attempts`: Attempts backend, migration
0007/least-privilege grants, typed Exams/Directory access ports, server-clock lifecycle,
policy acknowledgement, single session/device lease, assigned recovery and supervised
approval, typed frontend/visible heartbeat and actual PG/browser tests implemented.
Units API 221/web 29, types/build/contracts/source boundary and security passed.
Fresh corrected PG 69/69 passed including actual Attempts/Directory/Exams browser 6
each; migration 0001–0007 up/down/up. Earlier expanded run failed only wrong rate-code
assertion (68 passed/1 failed); corrected without weakening the limiter. Snapshot
paint-frame settling was added after the fresh run; final full gate must revalidate.
`test-load` passed 5/5 measured real-PG paths. Create implementation checkpoint, then
run `python scripts/tasks.py verify-sprint --sprint 06`. Freeze source/HEAD until it
finishes; only full PASS at that exact SHA permits evidence capture and Sprint 07.
No Sprint 06 PASS: finish contracts/source/security/load/build checks, inspect latest
visuals, record failures/repair, commit implementation, run full stable-SHA verifier,
capture evidence and checkpoint before Sprint 07. Do not reuse mixed diagnostic runs.

Sprint 06 scope:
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
