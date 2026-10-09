# NeuroProctor Enterprise

NeuroProctor Enterprise is a privacy-conscious, self-hostable remote examination monitoring platform under staged development. AI outputs are observations for human review, never proof of misconduct and never an automatic sanction.

The controlling plan is [`MASTER_CODEX_PROMPT.md`](MASTER_CODEX_PROMPT.md). Development uses synthetic data only. Production use, real biometric data, external model weights, university integrations, and deployment all require their documented approvals.

## Sprint 01 quick start

Prerequisites: Node.js 24+, Python 3.12+, `uv`, and Docker Desktop/Engine with Compose v2.

```powershell
python scripts/tasks.py bootstrap
python scripts/tasks.py test-all
python scripts/tasks.py dev
```

GNU Make users can use the matching `make` targets. Copy `.env.example` to `.env` and replace every placeholder with local disposable secrets before starting containers. The task runner refuses production-oriented operations in Sprint 01.

Services:

- Web: `http://localhost:5173`
- API: `http://localhost:8000`
- API docs (development only): `http://localhost:8000/docs`

See [`docs/progress/RESUME.md`](docs/progress/RESUME.md) for current gate status and exact continuation steps.

