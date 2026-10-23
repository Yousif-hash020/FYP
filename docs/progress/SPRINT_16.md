# Sprint 16 - Temporal Behavior / Versioned Monitoring Rules

## Identification

Status: FOCUSED_LOCAL_SOFTWARE_ACCEPTED (AI_CONTRACT_ONLY); declarative versioned monitoring rules, multi-frame sliding-window engine, stream interruption detection, forced-RLS PostgreSQL persistence, immutable signal triggers, and explainable review signals verified on branch `feature/antigravity-software`, 2026-10-23. Full prior-sprint/model acceptance remains open. Real model training, weight checkpointing, and independent benchmark evaluations belong to the Codex ML track. Authority: [consolidated handover](../specifications/NEUROPROCTOR_AUTHORITATIVE_HANDOVER.md), Part 4.

## Original requirements and acceptance

**Objective:** Turn uncertain, frame-level visual observations into explainable, policy-specific review signals over temporal sliding windows without autonomous disciplinary conclusions.

**Implement:**
- Versioned declarative exam rules: configurable thresholds for multi-person runs, candidate absence, sustained gaze diversion, mobile phone presence, and stream continuity interruptions.
- Multi-frame confirmation windows: eliminate transient single-frame glitches (blinks, quick head shifts, passing shadows).
- Chronology verification, sorting, and deduplication for dropped or out-of-order frames.
- Stream interruption detection: explicit technical classification of frame gaps or network drops as `STREAM_INTERRUPTION`; never construed as candidate misconduct.
- Alert storm mitigation via configurable per-rule cooldown periods.
- Honest phone attribution: always preserve `UNKNOWN_OWNERSHIP` when physical possession is unverified.
- Explainability: every signal contains natural-language factual justification and references underlying immutable frame receipts with `requires_human_review = True`.
- Persistence: forced Row Level Security (RLS) on policies and signals, plus procedural triggers blocking signal alteration or deletion.
- REST endpoints mounted under `/api/v1/temporal`.

## Architecture and Implementation

### 1. Temporal Monitoring Module (`neuroproctor.modules.temporal`)
- **Contracts (`contracts.py`)**:
  - `RuleType`: `MULTIPLE_PERSONS`, `CANDIDATE_ABSENT`, `SUSTAINED_GAZE_AWAY`, `PHONE_DETECTED`, `STREAM_INTERRUPTION`.
  - `SignalSeverity`: `INFO`, `LOW`, `MEDIUM`, `HIGH`.
  - `SignalStatus`: `ACTIVE`, `RESOLVED`, `COOLDOWN_SUPPRESSED`.
  - `TemporalRuleConfig`: Per-rule configuration parameters (`min_duration_seconds`, `min_frame_count`, `min_confidence`, `cooldown_seconds`, `severity`).
  - `TemporalMonitoringPolicy`: Exam-scoped policy with `gap_tolerance_seconds` and declarative rule set.
  - `TemporalSignal`: Immutable review signal containing time window bounds (`start_pts`, `end_pts`, `duration_seconds`), `confidence`, `frame_count`, `explanation`, `details`, and `requires_human_review: bool = True`.
  - `TemporalEvaluationRequest`, `TemporalEvaluationResult`, `TemporalSignalQuery`, `TemporalSummaryView`.
- **Sliding-Window Rule Engine (`engine.py`)**:
  - Pure deterministic aggregator operating over chronological sequences of `FrameObservation` contracts.
  - Normalizes chronology: sorts frames by PTS and deduplicates identical timestamps.
  - Interruption detection: detects frame gaps exceeding `gap_tolerance_seconds` and emits `STREAM_INTERRUPTION` with severity `INFO` and explanation emphasizing technical continuity disruption.
  - Multi-frame confirmation runs: accumulates contiguous qualifying frames; only emits active signals when duration, frame count, and confidence thresholds are all met.
  - Cooldown suppression: marks subsequent qualifying runs within `cooldown_seconds` as `COOLDOWN_SUPPRESSED` to prevent alert fatigue.
  - Honest attribution: enforces `UNKNOWN_OWNERSHIP` in all mobile phone signals.
  - Strict human review guarantee: forbids autonomous cheating verdicts or academic penalties.
- **Persistence (`models.py`)**:
  - `TemporalPolicyRow` (`temporal_policies`): Exam-scoped versioned rules with `policy_data` JSONB.
  - `TemporalSignalRow` (`temporal_signals`): Immutable multi-frame signals with composite attempt foreign keys, PTS bounds, duration, confidence, and explanation.
- **Database Migration (`0017_temporal_monitoring_rules.py`)**:
  - Tables `temporal_policies` and `temporal_signals` with composite foreign keys to `exams_exams` and `attempts_attempts`.
  - Forced Row Level Security (`ENABLE/FORCE ROW LEVEL SECURITY`) with `institution_id::text = current_setting('np.institution_id', true)`.
  - **Signal Immutability Trigger** (`np_guard_temporal_signal_immutable`): Strictly blocks direct SQL `UPDATE` and `DELETE` on `temporal_signals`.
- **Decoupled Ports & Admission (`ports.py`, `neuroproctor.modules.attempts.temporal_access`)**:
  - `SQLAttemptTemporalAccess` verifies attempt candidate ownership or staff review privileges (`invigilator`, `reviewer`, `exam_admin`).
- **Repository (`repository.py`)**:
  - Atomic policy storage/retrieval with automatic version incrementing.
  - Cross-domain evaluation orchestration: queries underlying `FrameObservation` contracts via `ObservationRepository.list_frames`, evaluates sliding windows via `TemporalRuleEngine`, and persists review signals in `temporal_signals`.
  - Filtered signal querying (`rule_type`, `severity`, `status`, PTS range) and summary metrics calculation.
- **REST Endpoints (`router.py`)**:
  - `GET /api/v1/temporal/exams/{exam_id}/policy`: Fetch active temporal monitoring policy.
  - `PUT /api/v1/temporal/exams/{exam_id}/policy`: Declare or update versioned monitoring rules (staff only).
  - `POST /api/v1/temporal/attempts/{attempt_id}/evaluate`: Run temporal window evaluation across recorded frames.
  - `GET /api/v1/temporal/attempts/{attempt_id}/signals`: Query review signals.
  - `GET /api/v1/temporal/attempts/{attempt_id}/summary`: Aggregated signal counts, severities, and gap metrics.

## Technologies and Implementation Details

- **Backend**: Python 3.12.14, Pydantic 2.14.0, SQLAlchemy 2.0.44, FastAPI 0.133.0, Alembic.
- **Database**: PostgreSQL 16 with forced RLS and procedural PL/pgSQL immutability triggers.
- **Contracts**: OpenAPI 3.1.0 (`packages/contracts/api.openapi.json`) and TypeScript types (`apps/web/src/services/generated/api.d.ts`).
- **Media Scope**: Strictly video-only. All microphone, audio, and speech processing remains decommissioned.

## Tests, Verification and Outcome

### 1. Unit Tests (`apps/api/tests/temporal/`)
- `test_contracts.py` (4 tests): Rule configuration validation, policy defaults and uniqueness, signal contracts, summary views.
- `test_engine.py` (8 tests): Chronology sorting, deduplication, stream interruption gap detection, multi-person confirmation windows, candidate absence runs, sustained gaze diversion, transient glance rejection, phone detection with `UNKNOWN_OWNERSHIP`, and cooldown suppression.
- `test_repository.py` (2 tests): Policy default fallback, version incrementing and persistence.
- Result: **14 passed in 3.64s**.

### 2. Database & API Integration Tests (`apps/api/integration_tests/test_temporal_database.py`)
- Executed via `scripts/authorization_integration.py --mode temporal` in a disposable PostgreSQL database.
- Full Alembic migration round-trip verified: `upgrade head` -> `downgrade base` -> `upgrade head` (0001 through 0017) with zero residual tables on downgrade.
- Verified:
  1. `relrowsecurity` and `relforcerowsecurity` active on `temporal_policies` and `temporal_signals`.
  2. Versioned exam policy PUT and GET via API.
  3. Frame ingestion followed by sliding-window temporal evaluation.
  4. Generation of `STREAM_INTERRUPTION`, `MULTIPLE_PERSONS`, and `PHONE_DETECTED` signals with `requires_human_review = True`.
  5. Immutability trigger blocks direct SQL `UPDATE` and `DELETE` on `temporal_signals`.
  6. Signal querying with filters.
  7. Aggregated summary metrics (interruption counts, max gap).
  8. Cross-tenant isolation blocking foreign tenant access.
- Result: **1 passed in 4.40s**.

### 3. Boundary, Health, and Static Analysis
- `tests/test_module_boundaries.py`: 1 passed (strict boundary rules, zero illegal imports).
- `tests/test_health.py`: 7 passed (OpenAPI synchronization verified).
- `mypy src/neuroproctor/modules/temporal src/neuroproctor/modules/observations`: **Success: no issues found in 14 source files**.
- `npm test -- --run` in `apps/web`: **109 passed across 18 test files**.
- `npx tsc --noEmit` in `apps/web`: **Clean type check, 0 errors**.

## Academic Notes

Software contracts, sliding-window algorithms, database immutability triggers, and REST endpoints are verified on branch `feature/antigravity-software`. Deep learning model training and raw detection weights remain assigned to Codex under the dedicated ML track. Temporal signals provide structured, explainable visual evidence to human invigilators and strictly forbid automated cheating determinations.
