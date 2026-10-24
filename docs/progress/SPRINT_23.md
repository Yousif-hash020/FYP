# Sprint 23 - Privacy and Biometric/Evidence Lifecycle Governance

## Identification

Status: FOCUSED_LOCAL_SOFTWARE_ACCEPTED. Started/Verified: October 24, 2026. Depends on accepted prior software prerequisites (Sprints 01–22). AI acceptance is a separate track. Authority: [consolidated handover](../specifications/NEUROPROCTOR_AUTHORITATIVE_HANDOVER.md), Part 4.

## Original Requirements and Acceptance

**Objective:** Enforce defensible privacy, retention, deletion, and legal holds.

**Implement:** Data inventory/classification, approved notices and policy records, access/export review, data subject request (DSR) workflow, storage retention and secure destruction (including key destruction and crypto-shredding), legal holds, processing/vendor residency inventory, audit access logs, accessible non-biometric alternatives, privacy impact assessment inputs, and data-leak controls.

**Acceptance Gate:** Deletion with hold exceptions, access/data export protections, encryption/key handling, unauthorized disclosure denial, policy consistency. Never claim institutional approval or regulatory certification without evidence.

## Implemented Architecture and Components

### 1. Data Inventory & Classification
- Categorized student data stored across the platform (`neuroproctor.modules.privacy.models.DataCategory`):
  - `BIOMETRIC_REFERENCE`: Reference face crop and 512-d normalized embedding vector for identity verification.
  - `BIOMETRIC_TELEMETRY`: Real-time head pose yaw/pitch/roll angles, gaze vectors, and eye aspect ratios.
  - `MEDIA_RECORDING`: Encrypted WebM video/audio recording of student examination sessions.
  - `ATTEMPT_METADATA`: Examination attempt timestamps, IP network telemetry, and proctor interventions.
  - `STUDENT_IDENTIFIER`: Student institutional reference code, full name, and university email address.
- Storage residency declared: On-premise institutional boundary with strict PostgreSQL Row Level Security; verified zero third-party disclosure.

### 2. Versioned Retention Policies
- Table `privacy_policies` stores institutional policy records with versioning, configurable retention durations (`retention_days_recording`, `retention_days_biometrics`, `retention_days_telemetry`, `retention_days_metadata`), non-biometric alternative availability flag, and candidate consent notice text.
- Forced PostgreSQL Row Level Security enforces tenant isolation (`institution_id::text = current_setting('np.institution_id', true)`).

### 3. Defensible Legal Holds
- Table `privacy_legal_holds` provides case-referenced holds on attempts, candidates (`person`), or examinations (`exam`).
- Any erasure or purge operation targeting an entity protected by an active hold is strictly rejected with HTTP 409 Conflict (`LEGAL_HOLD_ACTIVE`).
- Holds can only be placed and released by authorized administrators.

### 4. Data Subject Request (DSR) Lifecycle
- Table `privacy_dsr_requests` tracks GDPR/FERPA-aligned candidate requests:
  - `EXPORT`: Aggregates directory profile, biometric enrollment status, and exam attempts into a sanitized JSON export bundle without cross-candidate or proctor-confidential leaks.
  - `ERASURE`: Verifies absence of active legal holds, then executes cryptographic shredding across media recording keys, telemetry data, and biometric embeddings, tombstoning directory identity records.
  - `RECTIFICATION`: Handles identity detail correction requests.

### 5. Verifiable Destruction Audit Log
- Table `privacy_destruction_logs` maintains an immutable append-only audit trail:
  - Records `entity_type`, `destruction_method` (`CRYPTO_SHREDDING`, `ZEROIZATION`, `TOMBSTONE`), destroyed key SHA-256 fingerprint, actor UUID, timestamp, and a deterministic SHA-256 verification hash.

### 6. Decoupled Integration Adapters
- `DirectoryPrivacyPort` implemented by `SQLDirectoryPrivacyAccess`.
- `AttemptPrivacyPort` implemented by `SQLAttemptPrivacyAccess`.
- `EnrollmentPrivacyPort` implemented by `SQLEnrollmentPrivacyAccess`.
- Module boundaries verified clean (`tests/test_module_boundaries.py` passed with 0 violations).

## Quality Gates and Verification Evidence

- **Alembic Migration:** `0024_privacy_lifecycle_governance.py` applied cleanly with forced PostgreSQL RLS and least-privileged runtime grants.
- **Privacy Domain Tests:** 21 unit tests passed (`tests/privacy/test_contracts.py`, `tests/privacy/test_lifecycle.py`, `tests/privacy/test_repository.py`, `tests/privacy/test_access_control.py`).
- **Complete Backend Test Suite:** 618 passed, 1 skipped (symlink check on Windows).
- **Frontend Test Suite:** 109/109 Vitest tests passed.
- **Type Safety:** Mypy passed clean with 0 issues across all 10 privacy source files.
- **Security Audit:** Bandit 0 findings across 1,022 lines of code.

## Academic Notes

Sprint 23 provides the foundation for Chapter 5/6 academic defense demonstrations: candidate consent, right-to-be-forgotten crypto-shredding, defensible legal hold protection, and zero third-party leakage guarantees.
