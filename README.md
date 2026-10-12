# NeuroProctor Enterprise

Current development checkpoint (2026-10-12): Sprint09 main components are implemented and accepted for the user-directed focused local scope; Sprint10 recording/protected-storage architecture is active. See [Sprint09 evidence](docs/progress/evidence/SPRINT_09.json) and [resume state](docs/progress/RESUME.md). This is not a fresh full-regression or production acceptance. Sprint08 native deadline case L05 remains unresolved and recorded; the user explicitly authorized continuation after core checks.

NeuroProctor Enterprise is a privacy-conscious, self-hostable remote examination monitoring platform under staged development. AI outputs are observations for human review, never proof of misconduct and never an automatic sanction.

The controlling plan is the latest [consolidated user handover](docs/specifications/NEUROPROCTOR_AUTHORITATIVE_HANDOVER.md). Earlier master prompts are superseded. Development uses synthetic data only. Ordinary local implementation is authorized after the baseline audit; large downloads, long GPU work, real student data, remote writes and production operations require their specific approvals.

Recovery audit: [completed-sprint health](docs/progress/COMPLETED_SPRINTS_HEALTH_AUDIT.md), [all locked dependencies](docs/progress/DEPENDENCY_AND_SOFTWARE_REQUIREMENTS.md), [25-sprint reconciliation](docs/progress/SPRINT_RECONCILIATION_MATRIX.md), [next development sequence](docs/progress/UPDATED_DEVELOPMENT_ROADMAP.md) and [12 AI work packages](docs/progress/AI_SPRINT_INTEGRATION_PLAN.md). Historical acceptance covers 01–07; fresh local baseline verification now passes (309API/40web/94PG, real IdP/SFU and nine image scans). Sprint08 capture software is now VERIFIED on `f44c500` (309API/82web/95PG; full real-service/browser/security gate PASS). The user replaced manual testing with autonomous positive/negative cases; the new controlled-native-API matrix and fresh full verifier are pending. Sprint09-25 remain gated until those software checks complete. No AI dataset/model is present or accepted. This remains a work in progress.

## Local development

Prerequisites: Node.js 24+, managed Python 3.12.14 (apps/api/.python-version; pinned Bandit is incompatible with Python3.14), `uv`, and Docker Desktop/Engine with Compose v2.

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
See [`exams-development.md`](docs/runbooks/exams-development.md). Flags govern disclosed capture availability; AI monitoring remains unavailable and missing models stay explicit.
Original fonts are self-hosted with notices at `/THIRD_PARTY_FONTS.txt`.

Attempt check-in at `/app/attempts` uses current enrollment/assignment, server UTC,
exact-policy acknowledgement, supervised alternatives and same-attempt recovery.
Single session/device leases prevent silent takeover; network loss is uncertain,
not misconduct. READY is not identity verification; inference remains absent.
See [`attempts-development.md`](docs/runbooks/attempts-development.md).

Historically, Sprint 07 media engineering passed its complete local gates: private self-hosted SFU/TURN,
cookie-authorized signaling, opaque isolated rooms, restricted source/role grants,
current-access revocation and an independent durable cleanup guard. No browser
URL bearer tokens. Physical-device permissions/UI belong to Sprint 08; recording
and inference are not implemented. Consult [`media-development.md`](docs/runbooks/media-development.md)
and the progress ledger for exact evidence and limitations. Local synthetic two-student
measurements do not establish university network readiness or 30-stream capacity.


## Academic overview, problem and objectives

Remote university exams need reliable identity/access controls, scoped scheduling, transparent student capture, authorized monitoring and reviewable observations. Target users are administrators, students, invigilators and reviewers. The FYP objectives combine reproducible software, tenant isolation and independently evaluated AI while reserving academic decisions to humans. Institutional permissions, consent/alternatives and privacy review precede real deployment.

## Actual architecture and technology stack

```mermaid
flowchart LR
    Browser[React browser] -->|same-origin cookie and CSRF| Proxy[Nginx]
    Proxy --> API[FastAPI modular API]
    API --> PG[PostgreSQL forced RLS]
    API --> Redis[Redis sessions]
    Browser -->|OIDC with PKCE| KC[Keycloak]
    Proxy -->|cookie signaling| SFU[Private LiveKit SFU]
    Browser -->|authorized WebRTC| SFU
    Guard[Independent removal guard] --> SFU
```

Locked frontend: React19.2.3, TypeScript5.9.3, rolldown-vite7.2.5, Tailwind4.1.18, Axios1.20.0 and LiveKit client2.22.4 for preserved UI/typed HTTP/media. Locked API: FastAPI0.143.0, Starlette1.7.0, SQLAlchemy2.1.4, asyncpg0.32.0, Alembic1.20.0, Redis8.1.0 and PyJWT2.15.1 for requests, migrations, durable authorization and sessions. PostgreSQL17, Redis8, Keycloak26.7.5 and patched LiveKit1.13.9 use constrained pinned containers; this does not claim all containers currently run. Testing: pytest9.1.1, Vitest5.0.3, Playwright1.64.0, Ruff0.14.2, mypy1.18.2, Bandit1.8.6, Trivy0.75.0. Full installed/missing inventory and lockfiles are linked above. AI/computer vision/registry, recording/evidence and operational telemetry remain planned.

## Complete original sprint index

Historical and fresh verification remain distinct. Each linked individual record covers objectives, features, architecture/files, packages, testing, outcome and remaining work.

### Sprint 01 - Project Foundation

Historical PASS; fresh local baseline verification PASS on fbc64eb. Actual source/test history and the audited scope are in the sprint record and health audit. [Sprint record](docs/progress/SPRINT_01.md).

### Sprint 02 - Authentication and Identity

Historical PASS; fresh local baseline verification PASS on fbc64eb. Actual source/test history and the audited scope are in the sprint record and health audit. [Sprint record](docs/progress/SPRINT_02.md).

### Sprint 03 - Security and Multi-Tenancy

Historical PASS; fresh local baseline verification PASS on fbc64eb. Actual source/test history and the audited scope are in the sprint record and health audit. [Sprint record](docs/progress/SPRINT_03.md).

### Sprint 04 - University Directory

Historical PASS; fresh local baseline verification PASS on fbc64eb. Actual source/test history and the audited scope are in the sprint record and health audit. [Sprint record](docs/progress/SPRINT_04.md).

### Sprint 05 - Examination Management

Historical PASS; fresh local baseline verification PASS on fbc64eb. Actual source/test history and the audited scope are in the sprint record and health audit. [Sprint record](docs/progress/SPRINT_05.md).

### Sprint 06 - Student Attempt Management

Historical PASS; fresh local baseline verification PASS on fbc64eb. Actual source/test history and the audited scope are in the sprint record and health audit. [Sprint record](docs/progress/SPRINT_06.md).

### Sprint 07 - LiveKit Infrastructure

Historical PASS; fresh local baseline verification PASS on fbc64eb. Actual source/test history and the audited scope are in the sprint record and health audit. [Sprint record](docs/progress/SPRINT_07.md).

### Sprint 08 - Student Camera, Microphone and Screen Capture

SOFTWARE_VERIFIED on `f44c500`; 42 capture controller cases within82 frontend tests,309 API tests and95 PostgreSQL integrations pass, with actual SFU publication/renewal/recovery, browser and security checks. The later user directive replaces manual sign-off with automated tests; native-API automation/full re-verification are pending, so sprint acceptance is not yet recorded. [Sprint record](docs/progress/SPRINT_08.md).

### Sprint 09 - Invigilator Live Monitoring Console

NOT STARTED here; approved requirements only. No completed implementation, sprint-specific package installation, tests or acceptance is claimed. [Sprint record](docs/progress/SPRINT_09.md).

### Sprint 10 - Secure Recording and Protected Evidence Storage

NOT STARTED here; approved requirements only. No completed implementation, sprint-specific package installation, tests or acceptance is claimed. [Sprint record](docs/progress/SPRINT_10.md).

### Sprint 11 - AI Serving, Model Registry and Fresh Local Training Infrastructure

NOT STARTED here; approved requirements only. No completed implementation, sprint-specific package installation, tests or acceptance is claimed. [Sprint record](docs/progress/SPRINT_11.md).

### Sprint 12 - Secure Biometric Enrollment, Consent and Alternatives

NOT STARTED here; approved requirements only. No completed implementation, sprint-specific package installation, tests or acceptance is claimed. [Sprint record](docs/progress/SPRINT_12.md).

### Sprint 13 - Continuous Face Verification and Re-Verification

NOT STARTED here; approved requirements only. No completed implementation, sprint-specific package installation, tests or acceptance is claimed. [Sprint record](docs/progress/SPRINT_13.md).

### Sprint 14 - Presentation Attack Detection and Media Integrity

NOT STARTED here; approved requirements only. No completed implementation, sprint-specific package installation, tests or acceptance is claimed. [Sprint record](docs/progress/SPRINT_14.md).

### Sprint 15 - Person, Mobile Phone, Objects, Tracking and Pose Observation

NOT STARTED here; approved requirements only. No completed implementation, sprint-specific package installation, tests or acceptance is claimed. [Sprint record](docs/progress/SPRINT_15.md).

### Sprint 16 - Temporal Behavior / Versioned Monitoring Rules

NOT STARTED here; approved requirements only. No completed implementation, sprint-specific package installation, tests or acceptance is claimed. [Sprint record](docs/progress/SPRINT_16.md).

### Sprint 17 - Incident Lifecycle and Evidence Integrity

NOT STARTED here; approved requirements only. No completed implementation, sprint-specific package installation, tests or acceptance is claimed. [Sprint record](docs/progress/SPRINT_17.md).

### Sprint 18 - Real-Time Assigned-Invigilator Alerts

NOT STARTED here; approved requirements only. No completed implementation, sprint-specific package installation, tests or acceptance is claimed. [Sprint record](docs/progress/SPRINT_18.md).

### Sprint 19 - Human Review, Decisions, Counterevidence and Appeals

NOT STARTED here; approved requirements only. No completed implementation, sprint-specific package installation, tests or acceptance is claimed. [Sprint record](docs/progress/SPRINT_19.md).

### Sprint 20 - Access-Controlled Reports and Operational Analytics

NOT STARTED here; approved requirements only. No completed implementation, sprint-specific package installation, tests or acceptance is claimed. [Sprint record](docs/progress/SPRINT_20.md).

### Sprint 21 - Evidence-Grounded AI Session Intelligence and Q&A

NOT STARTED here; approved requirements only. No completed implementation, sprint-specific package installation, tests or acceptance is claimed. [Sprint record](docs/progress/SPRINT_21.md).

### Sprint 22 - University SIS/LMS Adapters and Integration

NOT STARTED here; approved requirements only. No completed implementation, sprint-specific package installation, tests or acceptance is claimed. [Sprint record](docs/progress/SPRINT_22.md).

### Sprint 23 - Privacy and Biometric/Evidence Lifecycle Governance

NOT STARTED here; approved requirements only. No completed implementation, sprint-specific package installation, tests or acceptance is claimed. [Sprint record](docs/progress/SPRINT_23.md).

### Sprint 24 - Reliability, Telemetry, Recovery and Capacity

NOT STARTED here; approved requirements only. No completed implementation, sprint-specific package installation, tests or acceptance is claimed. [Sprint record](docs/progress/SPRINT_24.md).

### Sprint 25 - Final Hardening, Reproducible Release and FYP Delivery

NOT STARTED here; approved requirements only. No completed implementation, sprint-specific package installation, tests or acceptance is claimed. [Sprint record](docs/progress/SPRINT_25.md).

## AI development work packages

All are PLANNED / NOT EVALUATED. [AI plan](docs/progress/AI_SPRINT_INTEGRATION_PLAN.md) covers owning sprints, annotation/splits, model/training/optimization proposals, evaluation and integration.

### AI-WP01 - AI Environment and GPU Verification

Planned; no data version, trained architecture, optimization run, evaluation or accepted model integration. See the AI plan for requirements and acceptance.

### AI-WP02 - Dataset Collection and Processing

Planned; no data version, trained architecture, optimization run, evaluation or accepted model integration. See the AI plan for requirements and acceptance.

### AI-WP03 - Mobile Phone Detection

Planned; no data version, trained architecture, optimization run, evaluation or accepted model integration. See the AI plan for requirements and acceptance.

### AI-WP04 - Person and Prohibited Object Detection

Planned; no data version, trained architecture, optimization run, evaluation or accepted model integration. See the AI plan for requirements and acceptance.

### AI-WP05 - Face Detection and Landmark Estimation

Planned; no data version, trained architecture, optimization run, evaluation or accepted model integration. See the AI plan for requirements and acceptance.

### AI-WP06 - Face Verification

Planned; no data version, trained architecture, optimization run, evaluation or accepted model integration. See the AI plan for requirements and acceptance.

### AI-WP07 - Presentation Attack Detection

Planned; no data version, trained architecture, optimization run, evaluation or accepted model integration. See the AI plan for requirements and acceptance.

### AI-WP08 - Tracking and Pose Estimation

Planned; no data version, trained architecture, optimization run, evaluation or accepted model integration. See the AI plan for requirements and acceptance.

### AI-WP09 - Training Automation and Hyperparameter Optimization

Planned; no data version, trained architecture, optimization run, evaluation or accepted model integration. See the AI plan for requirements and acceptance.

### AI-WP10 - Model Registry and Export

Planned; no data version, trained architecture, optimization run, evaluation or accepted model integration. See the AI plan for requirements and acceptance.

### AI-WP11 - Secure Backend Integration

Planned; no data version, trained architecture, optimization run, evaluation or accepted model integration. See the AI plan for requirements and acceptance.

### AI-WP12 - Live Webcam Integration and Incident Evaluation

Planned; no data version, trained architecture, optimization run, evaluation or accepted model integration. See the AI plan for requirements and acceptance.

## Dataset/model catalogs and training methodology

Actual datasets used: NONE; dataset source/license/count/classes/processing/split/version: N/A. Actual trained/exported/accepted models: NONE; all model metrics NOT EVALUATED. Candidate datasets and their access/license blockers are listed separately in the AI plan. Old Kaggle artifacts are unavailable. No invented training commands are supplied because training source does not yet exist.

Planned pipeline: annotation/provenance/duplicate validation; source/person/video/session-isolated train/validation/holdout; train-only augmentation; validation-only bounded tuning; seeds/configs, early stopping, checkpoint/resume; independent webcam-style image/video evaluation. Use4GiB dedicated VRAM and preregistered applicable >=90% accuracy/P/R/F1 plus detection/biometric/PAD/tracking/pose/event gates. Webcam event evaluation is not yet implemented; false alerts/hour, FPS and PTS latency remain NOT EVALUATED.

## Security/privacy, results and current limitations

Actual implemented boundaries: OIDC/PKCE, cookie sessions, CSRF/Origin, resource authorization, forced tenant RLS, append-only audit and expiring restricted SFU grants. Fresh runtime acceptance is in the recovery reports. Biometric templates, protected recordings, evidence retention/deletion and appeal workflows are future scope, not deployed safeguards. No production, university capacity, legal compliance or model performance claim is made.

The recovery baseline passed after the narrow opt-in legacy Socket.IO repair and compatible isolated tooling. The completed Sprint08 verifier on `f44c500` passed309 API/82 frontend/95 PostgreSQL tests, real Keycloak/SFU, browser, contract/build/type and security gates. Historical acceptance and screenshots are preserved. The later user directive requires autonomous positive/negative capture tests; full software re-verification is pending. Real institution access and independently accepted AI remain unavailable. Status:01-07verified locally;08software verified but not accepted;09-25planned and gated.

## Testing and running AI

Actual task commands: `python scripts/tasks.py fmt`, `lint`, `typecheck`, `build`, `test-unit`, `test-contract`, `test-security`, `test-e2e`, `smoke`, `test-images`. Setup/dev commands appear above and in runbooks. `test-ai` explicitly reports not applicable until11 and is not a real model test. Dataset preparation/training/resume/evaluation/export/inference commands are NOT IMPLEMENTED; do not invent them.

## Folder structure, evidence and FYP guide

`apps/web`: React pages/typed adapters/browser suites. `apps/api`: modular API/unit+integration tests/Alembic. `infrastructure`: database/identity/media containers and Compose. `packages/contracts`: API schemas. `scripts`: reproducibility/security tasks. `docs/adr`, `docs/runbooks`, `docs/progress`: decisions/setup/sprints/evidence. No current ML training/registry directory or model cards exists.

[Detailed FYP implementation reference](docs/FINAL_PROJECT_IMPLEMENTATION_REFERENCE.md) maps source, chronology, DB/API decisions, tests, results and limitations. Introduction/problem/objectives: this overview. Requirements: canonical prompt/all25matrix. Design/implementation: ADRs, source and individual sprint records. AI methodology: plan until actual experiments. Evaluation/results: genuine dated outputs, separated from history. Discussion/conclusion/future work: truthful unfinished stages. Diagrams: actual architecture above and design docs; tables: health/dependencies/reconciliation/AI mapping; figures: dated `docs/visual-current` historical screenshots. Actual training configs/manifests/model cards/evaluation reports are absent until AI work happens; no academic reference is invented.

## Latest recovery verification snapshot

Isolated development Python3.12.14, exact75applicableAPIlockrecords and frozen/offline sync verified. Current source-bound Sprint08 suites:309 backend tests,82 frontend tests (including42 capture controller cases),2 SDK tests,16 route/auth browser tests and95 real PostgreSQL integrations pass. Actual Keycloak2, baseline SFU1, capture desktop/mobile2 and Directory/Exams/Attempts6each pass. Formatting/lint/typecheck/build and seven API contract checks/generated types pass. Bandit scans5713 source lines with0errors/0findings; pip/npm audits find0known vulnerabilities; nine nonempty image scans and three IaC invocations covering5Dockerfiles report0HIGH/CRITICAL. See [Sprint08 evidence](docs/progress/evidence/SPRINT_08.json). Counts of browser cases nested inside integration wrappers are not additive.

The earlier Python3.14Bandit scan skipped51files despite exit0 and is explicitly INVALID. The security gate now rejects incomplete coverage. Windows CRLF checkout drift was corrected by a repositoryLFpolicy without functional source changes. Historical screenshots were retained; fresh browser screenshots are in recovery artifacts. No Sprint08capture acceptance or AI model/data/training is claimed.

Sprint08 automated acceptance follows the [later user instruction](docs/specifications/SPRINT_08_AUTOMATION_OVERRIDE.md) and [positive/negative matrix](docs/runbooks/capture-automated-cases.md). Twelve earlier human cases retain passing evidence; seven remain historically unobserved, with no further manual input required. The new suite uses real Chromium media APIs, controlled device drivers and actual API/PostgreSQL/SFU services. `python scripts/tasks.py verify-sprint --sprint 08` requires a fresh complete source-bound automated capture matrix alongside all software/security gates. Physical hardware/OS indicators remain unattested. Implementation and actual results: [Sprint08](docs/progress/SPRINT_08.md).
