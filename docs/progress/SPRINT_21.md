# Sprint 21 - Evidence-Grounded AI Session Intelligence and Q&A

## Identification

Status: FOCUSED_LOCAL_SOFTWARE_ACCEPTED. Start: 2026-10-24. End: 2026-10-24. Source Branch: `feature/antigravity-software`. Authority: [consolidated handover](../specifications/NEUROPROCTOR_AUTHORITATIVE_HANDOVER.md), Part 4. AI model training/benchmarking is tracked separately under Codex ML.

## Original requirements and acceptance

**Objective:** Deliver deterministic, evidence-grounded session intelligence and verifiable question answering grounded strictly in actual authorized records with zero hallucinations.

**Implemented:**
- **Per-Student Session Overviews:** Computes duration in exam, connectivity health, stream continuity gap counts, identity verification status, candidate AI flag counts, human-adjudicated anomalies, and supervisory appeal verdicts.
- **Deterministic Templated Summary ($0 CPU Baseline):** Produces four factual, structured narrative sections (Timeline & State, Stream Connectivity, AI Behavioral Flags, Human Review & Appeals) with zero reliance on external LLM inference, ensuring zero hallucinations and deterministic reproducibility.
- **Evidence Citations:** Every summary claim and Q&A answer is backed by explicit `EvidenceCitation` records specifying source domain (`ATTEMPTS`, `INCIDENTS`, `APPEALS`), record ID, timestamp, and factual statement.
- **Verifiable Evidence-Grounded Q&A Service:** Answers operational, timing, connectivity, behavioral flag, and appeal questions strictly citing database records.
- **Speculative Query Rejection:** Explicitly rejects speculative questions, hypothetical scenarios, unrecorded external actions, and candidate mental intent (`is_supported=False`, confidence 0.0) with clear justification.
- **Immutable Q&A Audit Trail:** Persists all user queries, answers, support status, citations, and confidence scores to `question_answering_audits`.
- **Privacy-Safe Invalidation & Caching:** Persists cached summaries in `session_summary_cache` indexed by SHA-256 fingerprint over all session facts; supports cache invalidation and forced regeneration (`force_regenerate=True`).
- **Access Control & Multi-Tenant Scoping:**
  - Enforces authorization through attempts domain access port.
  - Multi-tenant isolation enforced via forced PostgreSQL Row Level Security (RLS) on `session_summary_cache` and `question_answering_audits`.

**Acceptance gates verified:**
- Zero hallucinated observations; every claim backed by verified evidence citations.
- Deterministic $0 CPU template fallback distinguishes factual system data from speculative inference.
- Speculative and ungrounded queries strictly rejected.
- Cache lifecycle and SHA-256 fact fingerprints verified across fresh generation, cache hit, and forced regeneration.
- Multi-tenant isolation and forced RLS verified on database tables.

## Features and architecture

### Architecture & Decoupled Domain
The session intelligence domain is implemented in `neuroproctor.modules.intelligence`:
- **`contracts.py`**: Pydantic v2 schemas defining `SummaryGenerationMode`, `EvidenceCitation`, `SessionSummarySection`, `SessionSummaryView`, `GenerateSummaryRequest`, `QuestionAnsweringRequest`, and `QuestionAnsweringResponse`.
- **`models.py`**: SQLAlchemy Declarative models (`SessionSummaryCacheRow`, `QuestionAnsweringAuditRow`) with UUID primary keys, tenant scoping, and JSON/citation storage.
- **`ports.py`**: Dependency inversion protocols (`AttemptSessionAccessPort`, `IncidentSessionAccessPort`, `AppealsSessionAccessPort`) with domain facts (`AttemptSessionContext`, `ContinuityFact`, `IncidentFact`, `DecisionFact`, `AppealFact`).
- **`repository.py`**: `IntelligenceRepository` orchestrating deterministic templated summaries, ground-truth fact extraction, SHA-256 cache fingerprinting, evidence-grounded Q&A, speculative question rejection, and immutable Q&A audit logging.
- **`router.py`**: FastAPI router mounted at `/api/v1/intelligence` with CSRF protection, tenant context propagation, and role authorization.

### Adapters
- **`attempts.intelligence_access.SQLAttemptIntelligenceAccess`**: Supplies session context, duration, and stream continuity events.
- **`incidents.intelligence_access.SQLIncidentIntelligenceAccess`**: Supplies candidate proctoring flags, severity levels, confidence, and detection status.
- **`appeals.intelligence_access.SQLAppealsIntelligenceAccess`**: Supplies human review decisions, rationales, and supervisory appeal verdicts.

### Database & Security
- **Migration `0022_session_intelligence_and_qa.py`**:
  - Tables: `session_summary_cache`, `question_answering_audits`.
  - Forced Row Level Security (RLS) with tenant policies checking `institution_id::text = current_setting('np.institution_id', true)`.
  - Table grants applied for `neuroproctor_app` role.

### Endpoints
- `POST /api/v1/intelligence/attempts/{attempt_id}/summary`
- `POST /api/v1/intelligence/attempts/{attempt_id}/qa`

## Technologies and implementation details

- **Backend**: Python 3.12.14, FastAPI, SQLAlchemy 2.0 Async, Pydantic v2, Alembic, PostgreSQL 16.
- **Frontend Sync**: OpenAPI 3.1.0 synchronized to `packages/contracts/api.openapi.json` and TypeScript types generated in `apps/web/src/services/generated/api.d.ts`.
- **Quality Gates**:
  - `mypy` strict mode clean across all intelligence source files and tests (0 errors in 10 source files).
  - `bandit` security audit passed on `neuroproctor.modules.intelligence` with 0 findings.
  - Architecture boundary test passed with 0 illegal cross-domain imports.

## Tests, challenges and outcome

### Focused Test Suite
- `apps/api/tests/intelligence/test_contracts.py` (4 tests: default generation mode, text bounds, confidence bounds, serialization)
- `apps/api/tests/intelligence/test_repository.py` (4 tests: unauthorized access denial, attempt not found, fresh deterministic summary generation with SHA-256 fingerprint, cache hit lifecycle)
- `apps/api/tests/intelligence/test_qa_grounding.py` (7 tests: unauthorized query denial, attempt not found, grounded duration, grounded connectivity with and without gaps, grounded incidents and flags, grounded decisions and appeals, rejection of speculative questions with audit persistence)
- Total module tests: 15/15 PASS.

### Full System Verification
- API pytest suite: 580 passed, 1 skipped (Windows symlink check), 0 failures.
- Web vitest suite: 109 passed, 0 failures.
- Web TypeScript compiler (`tsc --noEmit`): 0 errors.
- OpenAPI & TypeScript contract synchronization: 0 drift.

### Outcome
Sprint 21 evidence-grounded AI session intelligence, deterministic $0 CPU templated summaries, evidence citations, verifiable Q&A, and speculative rejection successfully verified and accepted.
