# Sprint 20 - Access-Controlled Reports and Operational Analytics

## Identification

Status: FOCUSED_LOCAL_SOFTWARE_ACCEPTED. Start: 2026-10-24. End: 2026-10-24. Source Branch: `feature/antigravity-software`. Authority: [consolidated handover](../specifications/NEUROPROCTOR_AUTHORITATIVE_HANDOVER.md), Part 4. AI model training/benchmarking is tracked separately under Codex ML.

## Original requirements and acceptance

**Objective:** Deliver accurate institutional reporting that strictly distinguishes AI observations from human-reviewed outcomes, alongside operational analytics and secure, verifiable exports.

**Implemented:**
- **Scoped Examination Summary Reports:** Aggregates enrolled attempts, candidate AI observation counts, verified human anomalies, dismissed flags, pending reviews, and appeal metrics.
- **Attempt Activity Timeline Reports:** Reconciles stream continuity events, AI candidate signals (with explicit statistical labels, confidence, uncertainty, and model versions), human review adjudications, student counterevidence submissions, and appeal verdicts.
- **Strict Distinction Invariant:** Algorithmic observations reflect unadjudicated candidate flags; raw AI detections are never represented as confirmed misconduct without human review.
- **Operational Analytics:** Calculates AI false-alarm rates (dismissals / total reviews), anomaly confirmation rates, mean reviewer decision latency (seconds), total appeals, and appeal overturn rates over configurable time windows.
- **Secure Verifiable Exports:** Generates CSV and JSON export artifacts with cryptographic SHA-256 manifests, 24-hour TTL expiry, and immutable download access logging (`report_download_audits`).
- **Role-Based Scoping & Tenant Isolation:**
  - `ADMIN`: Full institutional access to exam reports, student timelines, operational analytics, and export generation.
  - `PROCTOR`: Scoped strictly to exams and attempts for which the proctor is assigned as invigilator; denied access to institutional analytics.
  - `STUDENT`: Scoped strictly to their own attempt activity report; denied access to exams, peer attempts, and operational analytics.
  - Multi-tenant isolation enforced via forced PostgreSQL Row Level Security (RLS) on `report_exports` and `report_download_audits`.

**Acceptance gates verified:**
- Tenant/role/report-scope isolation verified across negative and positive access tests.
- Reconciles accurately with trusted source records without cross-domain model coupling.
- Cryptographic SHA-256 manifest verification and TTL expiration enforcement (410 Gone on expired download).
- Immutable export download audit trail with client IP tracking.
- Zero autonomous disciplinary penalties or "confirmed cheating" for unreviewed AI flags.

## Features and architecture

### Architecture & Decoupled Domain
The reporting domain is implemented in `neuroproctor.modules.reports`:
- **`contracts.py`**: Pydantic v2 schemas defining strict structures and bounds for `ExamSummaryReport`, `AttemptActivityTimelineReport`, `OperationalAnalyticsReport`, `CreateExportRequest`, and `ReportExportManifest`.
- **`models.py`**: SQLAlchemy Declarative models (`ReportExportRow`, `ReportDownloadAuditRow`) with UUID primary keys and tenant scoping.
- **`ports.py`**: Dependency inversion protocols (`ExamReportsAccessPort`, `AttemptReportsAccessPort`, `IncidentReportsAccessPort`, `AppealsReportsAccessPort`).
- **`repository.py`**: Report compilation, statistical calculations, CSV and JSON rendering, SHA-256 digest hashing, 24-hour expiry lifecycle, and download auditing.
- **`router.py`**: FastAPI router mounted at `/api/v1/reports` with CSRF protection, tenant context propagation, and role-based endpoints.

### Adapters
- **`exams.reports_access.SQLExamReportsAccess`**: Supplies exam scheduling, enrollment totals, and staff assignment verification.
- **`attempts.reports_access.SQLAttemptReportsAccess`**: Supplies attempt context, duration calculation, and stream continuity interruption events.
- **`incidents.reports_access.SQLIncidentReportsAccess`**: Supplies incident detection counts, severity breakdowns, and review latency measurements.
- **`appeals.reports_access.SQLAppealsReportsAccess`**: Supplies human review decisions, student counterevidence, and supervisory appeal adjudication metrics.

### Database & Security
- **Migration `0021_reports_and_analytics.py`**:
  - Tables: `report_exports`, `report_download_audits`.
  - Forced Row Level Security (RLS) with tenant policies checking `institution_id::text = current_setting('np.institution_id', true)`.
  - Table grants applied for `neuroproctor_app` role.

### Endpoints
- `GET /api/v1/reports/exams/{exam_id}`
- `GET /api/v1/reports/attempts/{attempt_id}`
- `GET /api/v1/reports/analytics`
- `POST /api/v1/reports/exports`
- `GET /api/v1/reports/exports/{export_id}`
- `GET /api/v1/reports/exports/{export_id}/download`

## Technologies and implementation details

- **Backend**: Python 3.12.14, FastAPI, SQLAlchemy 2.0 Async, Pydantic v2, Alembic, PostgreSQL 16.
- **Frontend Sync**: OpenAPI 3.1.0 synchronized to `packages/contracts/api.openapi.json` and TypeScript types generated in `apps/web/src/services/generated/api.d.ts`.
- **Quality Gates**:
  - `mypy` strict mode clean across all report source files.
  - `bandit` security audit passed on `neuroproctor.modules.reports` with 0 findings.
  - Architecture boundary test passed with 0 illegal cross-domain imports.

## Tests, challenges and outcome

### Focused Test Suite
- `apps/api/tests/reports/test_contracts.py` (5 tests: schema validation, bounds, enums, SHA-256 format)
- `apps/api/tests/reports/test_repository.py` (9 tests: exam aggregation, attempt reconciliation, analytics calculation, JSON/CSV exports, TTL expiry, download auditing)
- `apps/api/tests/reports/test_access_control.py` (6 tests: role-scoped denials for student, unassigned proctor, analytics access, and unauthorized export download)
- Total module tests: 20/20 PASS.

### Full System Verification
- API pytest suite: 565 passed, 1 skipped (Windows symlink check), 0 failures.
- Web vitest suite: 109 passed, 0 failures.
- Web TypeScript compiler (`tsc --noEmit`): 0 errors.
- OpenAPI & TypeScript contract synchronization: 0 drift.

### Outcome
Sprint 20 access-controlled reports, operational analytics, verifiable export manifests, and download auditing successfully verified and accepted.
