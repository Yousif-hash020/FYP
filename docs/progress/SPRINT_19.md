# Sprint 19 - Human Review, Decisions, Counterevidence and Appeals

## Identification

Status: FOCUSED_LOCAL_SOFTWARE_ACCEPTED. Start: 2026-10-24. End: 2026-10-24. Source Branch: `feature/antigravity-software`. Authority: [consolidated handover](../specifications/NEUROPROCTOR_AUTHORITATIVE_HANDOVER.md), Part 4. AI acceptance is tracked separately under Codex ML.

## Original requirements and acceptance

**Objective:** Give authorized university personnel, not AI, exclusive responsibility for adjudicating proctoring concerns and incidents.

**Implemented:**
- Reviewer queues and claiming with two-reviewer race prevention (`409 INCIDENT_ALREADY_CLAIMED`).
- Review decisions (`DISMISS`, `FOLLOW_UP_REQUIRED`, `CONFIRM_ANOMALY`, `ESCALATE`) with mandatory non-empty rationales and legal hold enforcement.
- Candidate conflict-of-interest checks preventing unauthorized or conflicted review staff from claiming incidents.
- Student statement and counterevidence submission attached directly to review incidents (supporting bounded statements and file attachments up to 25 MB).
- Formal student appeals workflow against confirmed anomalies or escalations.
- Independent supervisory review where the original reviewer is strictly forbidden from adjudicating the appeal (`403 CONFLICT_OF_INTEREST`).
- Tamper-resistant audit trail with SHA-256 incident event hash chaining across all human adjudications and status transitions.
- Multi-tenant isolation with forced PostgreSQL Row Level Security (RLS) on all tables (`current_setting('np.institution_id')`).
- Zero autonomous disciplinary penalties: algorithmic models only produce observational signals and candidate flags; all final disciplinary and academic determinations require explicit human adjudication.

**Acceptance gates verified:**
- Cross-tenant denial and tenant scoping enforced on all tables.
- Two-reviewer concurrency race condition protection verified.
- Student counterevidence submission and attachment verified.
- Independent supervisory adjudication conflict check verified.
- Zero autonomous disciplinary action invariant preserved.

## Features and architecture

### Architecture & Boundaries
The appeals and human review module is implemented in `neuroproctor.modules.appeals` with strict modular decoupling:
- **`contracts.py`**: Pydantic v2 schemas defining strict validation for decisions, counterevidence, appeals, supervisory adjudication, and reviewer claiming.
- **`models.py`**: SQLAlchemy Declarative models (`ReviewDecisionRow`, `StudentCounterevidenceRow`, `IncidentAppealRow`) with UUID primary keys and institutional tenant foreign keys.
- **`ports.py`**: Abstract dependency inversion interfaces (`IncidentAppealsAccessPort`, `ReviewStaffAdmissionPort`, `StudentAppealAdmissionPort`).
- **`repository.py`**: Core domain logic coordinating claims, decisions, counterevidence, appeals, status mutations, conflict-of-interest checks, and supervisory verdicts.
- **`router.py`**: FastAPI router mounted at `/api/v1/appeals` with CSRF protection, tenant context propagation, and role-scoped permissions (`PROCTOR`, `ADMIN`, `SUPERVISOR`, `STUDENT`).

### Adapters
- **`incidents.appeals_access.SQLIncidentAppealsAccess`**: Adapts incident queries, status mutations, legal hold toggles, and SHA-256 audit event hash chaining without cross-domain model leakage.
- **`exams.appeals_access.SQLExamAppealsAccess`**: Validates staff assignment and conflict-of-interest status against exam policies and rosters.
- **`attempts.appeals_access.SQLAttemptAppealsAccess`**: Verifies candidate identity, attempt ownership, and exam association.

### Database & Security
- **Migration `0020_human_review_and_appeals.py`**:
  - Tables: `review_decisions`, `student_counterevidence`, `incident_appeals`.
  - Forced Row Level Security (RLS) on all 3 tables with tenant policies checking `institution_id = current_setting('np.institution_id')::uuid`.
  - Table grants applied for `neuroproctor_app` role.

### Endpoints
- `POST /api/v1/appeals/incidents/{incident_id}/claim`
- `POST /api/v1/appeals/incidents/{incident_id}/decisions`
- `POST /api/v1/appeals/incidents/{incident_id}/counterevidence`
- `POST /api/v1/appeals/incidents/{incident_id}/appeals`
- `POST /api/v1/appeals/{appeal_id}/adjudicate`

## Technologies and implementation details

- **Backend**: Python 3.12.14, FastAPI, SQLAlchemy 2.0 Async, Pydantic v2, Alembic, PostgreSQL 16.
- **Frontend Sync**: OpenAPI 3.1.0 synchronized to `packages/contracts/api.openapi.json` and TypeScript types generated in `apps/web/src/services/generated/api.d.ts`.
- **Quality Gates**:
  - `mypy` in strict mode across 153 API source files with 0 errors.
  - `bandit` security audit passed on `neuroproctor.modules.appeals` with 0 findings.
  - Architecture boundary test passed with 0 illegal cross-domain imports.

## Tests, challenges and outcome

### Focused Test Suite
- `apps/api/tests/appeals/test_contracts.py` (6 tests: schema validation, bounds, enums)
- `apps/api/tests/appeals/test_independent_supervisory.py` (3 tests: independent supervisory review, conflict-of-interest 403, overturned appeal legal hold release)
- `apps/api/tests/appeals/test_repository.py` (9 tests: reviewer claims, race conditions, decisions, counterevidence, appeals, status transitions)
- Total module tests: 18/18 PASS.

### Full System Verification
- API pytest suite: 545 passed, 1 skipped (host symlink check), 0 failures.
- Web vitest suite: 109 passed, 0 failures.
- OpenAPI & TypeScript contract synchronization: 0 drift.

### Outcome
Sprint 19 human review, decisions, student counterevidence, and independent supervisory appeals software successfully verified and accepted.
