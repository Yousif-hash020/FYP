# Sprint 01 — Repository Foundation and Frontend Extraction

- Owner: Workspace / Platform Foundation
- Status: PASS
- Started: 2026-10-10 (Asia/Karachi)
- Completed: 2026-10-10T02:21:06+05:00
- Dependencies: Git, Node/npm, Python/uv, Chromium, Docker Compose

## Goal and scope

Preserve only the specified upstream React frontend, establish the monorepo and secure FastAPI shell, provide reproducible developer/CI commands, and record architecture/threat/provenance baselines. No real identity, authorization, AI, media, or student-data behavior is permitted in this sprint.

## Interfaces and data flow

Routes added: `GET /health/live`, `GET /health/ready`, `GET /api/v1/meta`. No tables, migrations, durable events, PII, biometrics, recordings, or external model data are introduced. The browser adapter uses credentialed same-origin semantics and does not persist bearer tokens. Preserved legacy direct calls are disabled by default.

## Roles/resources

No authenticated resource exists in Sprint 01. Every future business route remains absent. Public health and metadata reveal no operational secrets.

## Threat delta

Controls added for safe errors, request-ID validation, baseline security headers, dependency locking/scans, loopback-only development ports, non-root/read-only app containers, resource caps, and legacy-action blocking. OIDC/CSRF and tenant authorization are explicitly deferred to Sprints 02–03.

## Measured gates

Environment: Windows 10 / PowerShell, Node 24.12.0, npm 11.6.4, Python 3.12.14, uv 0.12.20, Chromium 156 test binary, Docker Engine 29.8.1, Docker Compose 5.5.1. Evidence was measured on 2026-10-10 (Asia/Karachi).

| Gate | Command | Result |
|---|---|---|
| Format | `python scripts/tasks.py fmt` | PASS; Ruff 10 files and Prettier selected new frontend boundaries |
| Lint | `python scripts/tasks.py lint` | PASS; Ruff 0 findings, ESLint 0 errors (2 inherited hook warnings) |
| Type safety | `python scripts/tasks.py typecheck` | PASS; mypy strict 10 files, TypeScript no errors |
| Build | `python scripts/tasks.py build` | PASS; Python sdist/wheel and Vite production bundle built; Vite reports an inherited >500 kB chunk warning |
| Unit/API | `python scripts/tasks.py test-unit` | PASS; API 5/5, web 2/2 |
| Contract/source boundary | `python scripts/tasks.py test-contract` | PASS; OpenAPI 1/1 and legacy backend/AI paths absent |
| Browser E2E | `python scripts/tasks.py test-e2e` | PASS; 8/8 Chromium desktop/mobile route checks |
| Security | `python scripts/tasks.py test-security` | PASS; Bandit 0 findings, pip-audit 0 known vulnerabilities, npm audit 0 vulnerabilities, secret scan 0 findings |
| Visual evidence | baseline and current desktop/mobile screenshots | PASS by inspection; original composition/styling preserved, misleading AI copy corrected |
| Compose smoke | `python scripts/tasks.py smoke` | PASS; config validated, images built, five services healthy, API readiness HTTP 200, clean teardown |

The final `python scripts/tasks.py verify-sprint --sprint 01` completed successfully at 2026-10-10T02:21:06+05:00. JUnit/JSON evidence is under ignored local `artifacts/test-results/`; reproducible commands and CI definitions are committed project inputs.

## Implemented components

- Frontend-only sparse extraction with recorded upstream commit and route/visual inventory.
- Typed credentialed HTTP/auth boundary with no new browser bearer-token persistence; legacy direct actions blocked by default.
- FastAPI app factory, settings, health/meta routes, UUID request correlation, structured request logs, safe errors, and security headers.
- Locked Python/JavaScript dependencies, API/web Dockerfiles, resource-capped loopback Compose definitions, cross-platform task runner, CI workflow, and source/secret checks.
- ADR-001, architecture context, threat model, compliance seed matrix, resume state, and machine-readable sprint ledger.

## Security repair evidence

The initial dependency audit found 13 high JavaScript advisories and Python advisories in old FastAPI/Starlette/pytest pins. Dependencies were upgraded within compatible supported releases, locks regenerated, and both audit tools rerun to zero known vulnerabilities. Tests were rerun after the upgrades.

## Known risks

1. Several preserved legacy screens still contain obsolete direct Axios/Socket.IO implementations. A startup interceptor denies them by default; each owning sprint must replace them through typed adapters.
2. The preserved frontend builds one approximately 804 kB minified chunk. It is functional but needs measured code-splitting work before performance release gates.
3. Docker Hub returned transient HTTP 500 token errors for several official-library repositories. Verified equivalent public-mirror images were digest-pinned; ongoing supply-chain/SBOM work remains scheduled for Sprint 25.

Checkpoint commit is recorded in the sprint ledger after creation.

