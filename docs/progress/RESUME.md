# Resume state

Sprints 01–06 PASS. Sprint 06 full verifier exited 0 at
2026-10-10T17:52:19.989375Z on unchanged implementation revision
`672d9d42136a3add47bcb00cd62695eba46884f2`. Evidence captured before HEAD changes:
`docs/progress/evidence/SPRINT_06.json`, 48 successful commands/hashes/image IDs,
immutable ignored local archives. API units 221, web 29, PG 69, actual
Attempts/Directory/Exams browser 6 each, route/auth 16 and real Keycloak 2 passed.
Migration 0001–0007 up/down/up; seven images/three IaC scans zero critical/high.
Desktop/mobile visuals reviewed. Earlier diagnostic failures retained in sprint
record, not accepted as PASS. No media, recording, inference or answer persistence yet.

Next: commit Sprint 06 evidence/docs checkpoint and push accepted history to private
`https://github.com/Yousif-hash020/FYP`, then automatically begin Sprint 07 design,
implementation and full verification on its feature branch. User explicitly requested
new repo FYP and completed-sprint pushes. Exact GitHub owner authenticated through
existing GCM; tokens never printed or written. Origin configured. Actions disabled
before first push to avoid hosted CI/cloud consumption; mandatory local gates remain.
No force pushes or uploads of ignored secrets/artifacts/weights/private data.

Sprint 07 scope: self-hosted LiveKit SFU/TURN, opaque one-attempt rooms, least-
privilege current eligibility tokens, student publish-only/assigned invigilator
subscribe-only/restricted services, active revocation/kick and reconnect denial,
two-student isolation and cross-exam/invalid grant/TURN tests; media not via app API.
Read-only official-source research found self-hosted LiveKit does not invalidate
tokens on participant removal and its browser SDK writes access_token into query
strings. Design must satisfy master F2 (no browser URL tokens) and active revocation;
do not silently waive these or substitute Cloud-only revocation. Research/design
continues before selecting a compatible secure signaling integration.

```powershell
git status --short --branch
Get-Content docs/progress/sprint-status.json
Get-Content docs/progress/SPRINT_06.md
```

Docker available; stopped without deleting persistent volumes. Local .env disposable
secrets ignored. Trivy local tool/cache ignored. Laptop 16 GB/no GPU; only synthetic
data authorized. No trained weights downloaded/imported/trained; all models missing.
University IdP/SIS/LMS, privacy/monitoring/accessibility approval, permitted model
licenses/datasets/quality/fairness evaluation, independent security acceptance,
authorized hardware/network/30-stream measurements, encrypted backup acceptance and
explicit production authorization remain absent. Software proceeds within scope;
production NOT_AUTHORIZED, CAPACITY_30_UNVERIFIED. Save exact unfinished gate and
restart commands on interruption; never imply work continues when agent is idle.
