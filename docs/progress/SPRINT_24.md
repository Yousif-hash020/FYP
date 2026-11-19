# Sprint 24 - Reliability, Telemetry, Recovery and Capacity

## Identification

Status: FOCUSED_LOCAL_SOFTWARE_ACCEPTED. Started/Verified: October 25, 2026. Depends on accepted prior software prerequisites (Sprints 01–23). AI acceptance is a separate track. Authority: [consolidated handover](../specifications/NEUROPROCTOR_AUTHORITATIVE_HANDOVER.md), Part 4.

## Original Requirements and Acceptance

**Objective:** Verify operational reliability under realistic synthetic workloads.

**Implement:** Privacy-redacted structured logs, trace IDs, API/media/AI latency, SFU QoS, queues, auth denials, recorder failures, metrics/alarms, health/live/ready checks, encrypted backups and restore drill, disaster recovery, failure injection, reconnect and idempotency, capacity model for bandwidth/CPU/GPU/storage, bounded load suites and P50/P95 measurements.

**Acceptance Gate:** Documented backup restore, fault/reconnect recovery, rate/resource limits, synthetic load-test results, measured bottlenecks and honest concurrency limits. Do not claim support for 100 users without testing on a suitable environment.

## Implemented Architecture and Components

### 1. Privacy-Redacted Structured Logging & Trace IDs
- **Trace Context Propagation:** `RequestContextMiddleware` generates and propagates unique request IDs and W3C-compatible trace IDs (`x-trace-id`, `traceparent`).
- **PII Scrubbing:** `PrivacyRedactedJsonFormatter` redacts sensitive tokens, credentials, student IDs, biometric secrets, and session cookies (`[REDACTED]`).
- **Route Template Sanitization:** Request paths in structured logs are derived from matched route templates (e.g. `/api/v1/exams/{exam_id}`) rather than untrusted raw paths to prevent sensitive query parameter or path identifier leaks.

### 2. High-Performance Telemetry Engine & Dynamic Alarms
- **Engine Architecture (`TelemetryEngine`):**
  - Thread-safe rolling window metrics buffer capped at 5,000 samples to prevent memory exhaustion.
  - Multi-percentile latency computation: P50, P90, P95, and P99 for API routes, SFU media transport, and AI inference pipelines.
  - Media & SFU QoS tracking: Packet loss percentage, jitter, bandwidth consumption, active streams.
  - System queue backpressure, authorization denials, and recorder failure bursts.
- **Dynamic Alarms:** Evaluates real-time incident thresholds:
  - `HIGH_API_LATENCY_P95`: P95 API latency > 500 ms.
  - `HIGH_PACKET_LOSS`: Media packet loss > 5.0%.
  - `RECORDER_FAILURES_BURST`: ≥ 3 recording pipeline failures within the sampling window.
  - `QUEUE_BACKPRESSURE`: Processing queue depth exceeding 50 items.
  - `AUTH_DENIAL_SURGE`: ≥ 10 authorization denials within the sampling window.

### 3. Deep Subsystem Health Probes
- `DatabaseSubsystemProbe`: Tests PostgreSQL connectivity latency (`SELECT 1`).
- `RedisSubsystemProbe`: Verifies cache and rate-limiting queue responsiveness.
- `SFUSubsystemProbe`: Probes WebRTC media bridge signaling and room availability.
- `StorageSubsystemProbe`: Probes evidence storage filesystem and verifies read/write integrity.
- Endpoint `GET /api/v1/telemetry/health/deep` returns composite status (`HEALTHY`, `DEGRADED`, `UNHEALTHY`) with granular per-subsystem latency and error reports.

### 4. Durable Request Idempotency & Fault / Reconnect Recovery
- **RFC-Compliant Replay:** `IdempotencyManager` tracks `Idempotency-Key` headers on mutating requests.
- **Payload Fingerprinting:** Computes SHA-256 digest of request bodies. Conflicting requests under identical keys are rejected with HTTP 409 Conflict (`IDEMPOTENCY_CONFLICT`).
- **Deterministic Replay:** Identical retries return previously cached response status and payload immediately without re-executing business logic.
- **Database Table `telemetry_idempotency_records`:** Persists idempotency keys with strict PostgreSQL Row Level Security (`institution_id`) and TTL expiration.

### 5. Encrypted Backups & Disaster Recovery Failure Drill
- **Encrypted Backup Engine (`scripts/backup_and_restore_drill.py`):**
  - Extracts full institutional tenant dataset across 8 core relational tables.
  - PBKDF2 HMAC-SHA256 key derivation with 100,000 iterations and 16-byte cryptographically secure salt.
  - Authenticated AES-256-GCM encryption with 96-bit unique nonce and 128-bit authentication tag.
- **Failure Injection Drill:**
  - Decryption with corrupted key strictly rejected with `InvalidTag`.
  - Decryption with single-bit corrupted ciphertext strictly rejected with `InvalidTag`.
- **Restoration Integrity:**
  - Plaintext decrypted from artifact verified 100% bit-for-bit identical (matching original SHA-256 digest `a361be24925c8b38936e9374b3dca486ea9369f6ef22a38feec4fc77dd0e238e`).
  - Row counts across all tables verified identical. Report persisted to `artifacts/backups/drill_report.json`.

### 6. Hardware-Grounded Capacity Model & Honest Concurrency Bounds
- Grounded on actual development environment hardware: Windows laptop, 32 GB RAM, 4 GB discrete VRAM (NVIDIA GTX 1650 Ti), 8 CPU cores.
- **Per-Session Resource Envelope:**
  - Media bandwidth: 1.2 Mbps WebM video + 0.1 Mbps signaling = 1.3 Mbps per candidate.
  - Neural inference: 120 MiB VRAM per worker session, 45 ms per frame inference budget.
  - Server memory: 128 MiB RAM per active proctoring connection.
- **Honest Concurrency Limits:**
  - Max concurrent real-time AI sessions on local hardware: **20 sessions** (bounded by 4 GB discrete VRAM).
  - CPU-only fallback limit: **6 concurrent sessions** (bounded by 8 CPU cores).
  - Network uplink limit: **70 concurrent video streams** on 100 Mbps uplink.
  - **Rejection of Unsubstantiated Claims:** The system explicitly denies support for 100 concurrent users on standalone single-node hardware without clustered multi-GPU scaling.

## Quality Gates and Verification Evidence

- **Alembic Migration:** `0025_reliability_telemetry_idempotency.py` applied cleanly with forced PostgreSQL RLS and least-privileged runtime grants (`telemetry_idempotency_records`, `telemetry_snapshots`).
- **Telemetry Domain Tests:** 26 unit tests passed in 4.50s (`apps/api/tests/telemetry/`):
  - `test_capacity_model.py`: 3 passed.
  - `test_engine_and_alarms.py`: 6 passed.
  - `test_idempotency.py`: 4 passed.
  - `test_load_and_capacity.py`: 1 passed.
  - `test_privacy_logging.py`: 5 passed.
  - `test_router.py`: 7 passed.
- **Complete Backend Test Suite:** 644 passed, 1 skipped (symlink check on Windows).
- **Frontend Test Suite:** 109/109 Vitest tests passed cleanly in 42.37s.
- **Type Safety:** Mypy passed clean with 0 issues across all 10 telemetry source files.
- **Security Audit:** Bandit 0 findings across 1,197 lines of code.
- **Architecture Integrity:** Module boundaries test passed with 0 illegal cross-domain persistence imports.
- **Disaster Recovery Drill:** Fully verified in 0.19s with tamper detection and bit-for-bit restore verification.

## Academic Notes

Sprint 24 completes the operational reliability and resilience requirements for academic defense (Chapter 5 Implementation & Chapter 6 Evaluation). It establishes an honest, empirically grounded capacity boundary that demonstrates rigorous engineering judgment rather than theoretical over-claiming.
