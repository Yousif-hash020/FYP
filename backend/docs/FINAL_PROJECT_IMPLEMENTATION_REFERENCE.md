# Final project implementation reference - work in progress

Latest release validation (2026-10-29 Pakistan time): the actual LiveKit subscriber/Chromium recorder, private encrypted SeaweedFS S3 object, manifest hash, invigilator observation component and assigned-reviewer browser playback now pass. Four main lifecycle cases plus a post-SFU-recreation repeat pass; API/frontend/worker counts are 682/113/34. This is synthetic video and unavailable analysis, not qualified AI. Egress is absent, model/target-deployment gates remain blocked, and Sprint 25 stays ACTIVE. [Release record](ai/SPRINT25_RELEASE_VALIDATION.md). Earlier checkpoints below remain history.

Current checkpoint (2026-10-28): Sprint 25 local RTC recovery is verified by ten native SFU recreation cycles and twelve real browser lifecycle/observation-pipeline cases. The Docker NAT loopback-candidate fault is fixed; schema 0026 and the original backup are preserved. Synthetic unavailable observations reach the actual authenticated dashboard component. This does not enable or qualify AI models. Whole API lint, strict typing and all 8 automated capture scenarios now pass; broader release/model acceptance keeps Sprint 25 active. [Current record](progress/SPRINT_25.md), [evidence](progress/evidence/SPRINT_25.json), [RTC root cause](ai/RTC_RELIABILITY.md). Earlier checkpoints below remain historical. Configured SFU/Redis health probes and the optional recording-triggered dispatcher now have focused real-service verification; recorder bytes/model qualification remain open. 

Current checkpoint (2026-10-22): Sprint 13 metadata/API/UI software is verified for the focused scope on bcb7a52/d4057e9: three actual PostgreSQL/API, five core, two settings, five UI/service and four synthetic layout cases, plus independent six-view review. Sprint 14 initial unmounted PAD metadata contracts/orchestration are verified on c0c682d with five main private-port cases and scoped static/security checks. Real models, capture, owning PAD adapters, attack metrics, full Sprints 11-14 and production acceptance remain open. [Resume state](progress/RESUME.md) preserves limits and exact source-bound evidence. Earlier summaries below are historical snapshots.

Current local baseline: VERIFIED COMPLETE01-07 on `fbc64eb9204be1c8a4acf90510fa78c58780085a`; 309API/40web/94PG and actual service/browser/security gates pass. See [current recovery audit](progress/COMPLETED_SPRINTS_HEALTH_AUDIT.md). Sprint08 software is VERIFIED by the full `f44c500` automatic gate (309API/82web/95PG, actual services/browser/security); native acceptance remains blocked; all model and production gates remain open.

Continuous factual FYP record, not final-delivery acceptance. [Authority](specifications/NEUROPROCTOR_AUTHORITATIVE_HANDOVER.md). Recovery2026-10-11, baselinea36937a2e05f185e8017da862a1e3794be53b066. Original25sprints approved;01-07historical and fresh local baseline PASS,08software verified with native acceptance pending and09-25not implemented. No accepted AI dataset/model exists. Unknown dates/configurations/metrics remain NOT RECORDED/NOT EVALUATED.

## Verified development chronology and evidence discipline

Historical ledger and evidence02-07 record accepted source/test history. Accepted07SHA039aae1a5fd1e7335743f50209b43e5249f62ac1 and baseline match in implementation/lock/config files. Recovery checked branch/worktree/reflog/stash without finding08code. User deleted the old master and supplied full25authority. Read-only audit preceded authorized small installs and a minimal legacy socket repair; the user separately approved cold test-stack downloads. Preserve historical acceptance and report current checks separately. Never bind an acceptance claim to mutable/uncommitted code.

## Verified API, database, frontend and media design

Actual modules: metadata/health, identity, authorization, directory, exams, attempts, media under apps/api/src/neuroproctor. Identity checks issuer/audience/signature/time, PKCE/state/nonce and cookie/CSRF session revocation. Authorization checks tenant/role/resource and uses a limited runtime role. Directory holds institutions/people/support/rosters and bounded transactional import receipts. Exams holds UTC schedules/state, immutable policies, enrollment and invigilator assignments. Attempts holds authoritative lifecycle/time/policy acknowledgement, device/session lease generation, supervised alternatives and recovery. Media grants hold isolated opaque rooms/current eligibility and restricted expiring publication/subscription. No API relay of raw media.

Migrations0001-4: tenants/principals/role/audit, session revocation, tenant immutability, clock-independent generation.0005: institutional directory/people/support/rosters/import receipts.0006: exams/policies/enrollment/staff.0007: attempts/acknowledgements/events/receipts/leases.0008: media rooms/grants and terminal cleanup. Composite tenant constraints, forced RLS and immutable audit require actual PG negative tests; source inspection is not live isolation acceptance. Exact schema/OpenAPI/generated types reside in packages/contracts and web services/generated. No later inference/evidence/review schema is claimed.

React uses typed same-origin HttpOnly-cookie/CSRF adapters; Nginx fronts API and cookie-authorized SFU signaling. Media travels through authorized WebRTC/SFU/TURN. The independent guard owns a private bounded SQLite journal and original grant expiry/removal retry; single-worker local operation is not HA. The SDK adaptation is pinned by SHA and fails closed if it changes, removing query bearer insertion without global WebSocket replacement.08must retain the existing attempt device UUID/lease generation and consented controls, preview and complete track/timer cleanup.

## Decisions, dependencies, commands and security methodology

Actual ADRs/runbooks document the seven accepted module stages. [Complete dependency inventory](progress/DEPENDENCY_AND_SOFTWARE_REQUIREMENTS.md) covers all76API/427webrecords, tool/service state, sources, commands and size estimates. Do not replace pins with global packages/latest. Current host Node24.18.0/npm11.16.0 passes initial web gates; global Python3.14.6 is not project installation. Container versions are pinned, engine29.8.2/Compose5.5.1 available. Later technologies/licenses must be selected at actual owner sprints.

Source-defined tasks: bootstrap; generate_dev_env.py; fmt/lint/typecheck/build/test-unit/test-contract/test-security/test-e2e/smoke/test-images/dev. Local credentials are ignored and disposable. Verifier requires a stable committed implementation snapshot. Use actual positive/negative tenant/role/resource/CSRF/lease/policy/replay tests; real PG migrations roundtrip; real synthetic Keycloak browser login/revocation/outage; real SFU source isolation/expiry/revocation/TURN/guard outage; dependency/Bandit/secret/image/IaC checks; desktop/mobile review. Native human device picker evidence is separate. No mocks-only, historical-count or skipped-check acceptance.

## All25 original software stages

The following scope/acceptance requirements are plans unless actual sources/evidence in the linked individual record establish otherwise. Future endpoints/tables/packages/start/end/testing outcomes are NOT RECORDED rather than guessed. The [current health matrix](progress/COMPLETED_SPRINTS_HEALTH_AUDIT.md) qualifies fresh01-07status.

### Sprint 01 - Project Foundation

Status: historical PASS; fresh local baseline verification PASS onfbc64eb; regression rechecked in the fullf44c500 gate. [Individual record](progress/SPRINT_01.md).

Original requirements: canonical Part2. Accepted architecture/source/features/packages/tests: individual sprint record. Fresh execution/remaining gates: current health audit.

### Sprint 02 - Authentication and Identity

Status: historical PASS; fresh local baseline verification PASS onfbc64eb; regression rechecked in the fullf44c500 gate. [Individual record](progress/SPRINT_02.md).

Original requirements: canonical Part2. Accepted architecture/source/features/packages/tests: individual sprint record. Fresh execution/remaining gates: current health audit.

### Sprint 03 - Security and Multi-Tenancy

Status: historical PASS; fresh local baseline verification PASS onfbc64eb; regression rechecked in the fullf44c500 gate. [Individual record](progress/SPRINT_03.md).

Original requirements: canonical Part2. Accepted architecture/source/features/packages/tests: individual sprint record. Fresh execution/remaining gates: current health audit.

### Sprint 04 - University Directory

Status: historical PASS; fresh local baseline verification PASS onfbc64eb; regression rechecked in the fullf44c500 gate. [Individual record](progress/SPRINT_04.md).

Original requirements: canonical Part2. Accepted architecture/source/features/packages/tests: individual sprint record. Fresh execution/remaining gates: current health audit.

### Sprint 05 - Examination Management

Status: historical PASS; fresh local baseline verification PASS onfbc64eb; regression rechecked in the fullf44c500 gate. [Individual record](progress/SPRINT_05.md).

Original requirements: canonical Part2. Accepted architecture/source/features/packages/tests: individual sprint record. Fresh execution/remaining gates: current health audit.

### Sprint 06 - Student Attempt Management

Status: historical PASS; fresh local baseline verification PASS onfbc64eb; regression rechecked in the fullf44c500 gate. [Individual record](progress/SPRINT_06.md).

Original requirements: canonical Part2. Accepted architecture/source/features/packages/tests: individual sprint record. Fresh execution/remaining gates: current health audit.

### Sprint 07 - LiveKit Infrastructure

Status: historical PASS; fresh local baseline verification PASS onfbc64eb; regression rechecked in the fullf44c500 gate. [Individual record](progress/SPRINT_07.md).

Original requirements: canonical Part2. Accepted architecture/source/features/packages/tests: individual sprint record. Fresh execution/remaining gates: current health audit.

### Sprint 08 - Student Camera, Microphone and Screen Capture

Status: SOFTWARE_VERIFIED onf44c500;19 native observations BLOCKED; acceptance not recorded. [Individual record](progress/SPRINT_08.md).

Explicit camera/microphone/screen controls; previews; device selection; capture status; resource cleanup; short-lived grant renewal; bounded network recovery/expiration. Full regression/security and actual synthetic SFU integration now PASS; human native-browser permission evidence remains required. The missing historical implementation was reconstructed using the verified contracts.

### Sprint 09 - Invigilator Live Monitoring Console

Status: NOT STARTED here. [Individual record](progress/SPRINT_09.md).

**Objective:** Secure live monitoring for only assigned invigilators.

**Implement:** Authorized multi-stream live grid, responsive existing-style UI, student/session search and filtering, full-screen viewer, participant/camera/screen-share state, connection/media QoS, bandwidth-aware subscription, disconnected/reconnecting badges, session-specific secure communication/reverification request where policies allow, token/session expiry behavior and forced subscription removal on assignment revocation.

**Security:** Enforce permissions at server-side assignment and LiveKit grant/subscription layers. Never cross-tenant, cross-exam or global stream broadcast; preserve existing WebRTC/SFU architecture.

**Acceptance gate:** Authorized assigned viewer works; unassigned/revoked viewer denied and removed; cross-tenant isolation; low-bandwidth/quality changes; reconnect; UI accessibility and desktop/mobile; real local SFU smoke using synthetic media. Document actual tests, failures, files and screenshots.

### Sprint 10 - Secure Recording and Protected Evidence Storage

Status: NOT STARTED here. [Individual record](progress/SPRINT_10.md).

**Objective:** Secure, authorization-bound media recording and integrity-protected private storage.

**Implement:** LiveKit Egress or verified compatible recorder, private S3-compatible storage (evaluate MinIO), opaque object keys, encryption at rest, recording segment/session metadata, SHA-256 integrity hashes, integrity-protected manifests, timestamps and timebase, private retrieval/replay/signed access, audit every read, partial recording/error and interrupted egress recovery, configurable retention/deletion/legal-hold hooks, least-privilege service credentials. Recording must not route full media through the normal transactional API.

**Safety/privacy:** Only collect recordings with policy/legal approval and conspicuous participant notice; no unauthorized recording of real students. A file hash proves post-capture integrity, not camera/source authenticity.

**Acceptance gate:** Authorized create/replay, unauthorized and cross-tenant denial, private bucket/network isolation, hash-tamper detection, partial/failing recording, cleanup, deletion/hold semantics and audit evidence.

### Sprint 11 - AI Serving, Model Registry and Fresh Local Training Infrastructure

Status: Focused model-registry/governance and training software foundations verified; actual training/model acceptance remains open. [Individual record](progress/SPRINT_11.md).

**Objective:** Implement secure AI inference contracts and the foundation for a new, reproducible local training program.

**Implement:** Isolated AI inference adapters/gateway with authenticated service principals, tenant/attempt-scoped work, typed schemas/versions, frame PTS and request IDs, bounded queues, backpressure, timeouts, rate/size limits, health observability, CPU/GPU selection and safe disabled/unconfigured states. Registry records models, tasks, artifact hashes, dataset provenance, licenses, evaluation gates and promotion/rollback; secure quarantined bundle import, safe loader formats (no arbitrary untrusted pickle execution), import validation and staged approval. Implement `MODEL_NOT_CONFIGURED` and `NOT_ANALYZED` instead of fake results.

**Training workstream starts here:** Verify actual 4 GB GPU, drivers/PyTorch/environment, disk, config/train/eval scripts, checkpoint resume, experiment tracking, dataset acquisition/cleaning and video test harness. All old Kaggle artifacts unavailable. Build **new** dataset and training pipeline; allowed licensed pretrained weights as starting points. Do not represent serving-platform contract acceptance as model acceptance.

**Acceptance gate:** Security/tenant negative tests, schema/PTS validation, corrupt model rejection, absent model behavior, production TEST_MODE refusal, rollback, bounded resource usage, model registry status, API contracts and reproducible local ML smoke. Mark `AI_CONTRACT_ONLY` when no accepted models are present; separately `AI_MODEL_ACCEPTED` only after real independent evaluation.

### Sprint 12 - Secure Biometric Enrollment, Consent and Alternatives

Status: Focused consent/reference/assisted software verified; actual biometric capture/models and complete acceptance remain open. [Individual record](progress/SPRINT_12.md).

**Objective:** Establish protected quality-checked student identity reference enrollment.

**Implement:** Explicit approved processing basis/notice, authorized identity capture, face/landmark and quality assessment (lighting, occlusion, blur, multiple faces), encrypted minimal embeddings/templates, strict key/access controls, reference version/expiry/revocation/deletion, per-tenant and per-student isolation, audit, consent withdrawal handling as required, assisted non-biometric fallback and accessible UX. No raw biometric capture without institutional/participant authorization.

**AI track:** Evaluate appropriate licensed face detection/quality models and independently test localization and robustness. Synthetic mock flows only prove contracts, not biometric correctness.

**Acceptance gate:** Unauthorized/invalid/low-quality enrollment denial, encryption and template isolation, cleanup and withdrawal, supervised alternatives, audit, accessibility, quality evaluation and documented external approval blockers.

### Sprint 13 - Continuous Face Verification and Re-Verification

Status: Focused metadata/API/UI software verified on bcb7a52/d4057e9; real identity matching, unattended execution and full/model acceptance remain open. [Individual record](progress/SPRINT_13.md).

**Objective:** Identity checks during authorized live attempts with calibrated uncertainty.

**Implement:** Pre-exam and policy-cadence checks, event/reconnect/reverification triggers, secure reference retrieval, separate tracking from identity claims, face-quality gate, calibrated thresholds and outcomes `MATCH`, `NON_MATCH`, `UNCERTAIN`, `NO_FACE`, `MULTIPLE_FACES`, `MODEL_NOT_CONFIGURED`; bounded retries, staff-assisted verification and audit.

**AI track:** Evaluate licensed appropriate embeddings/verification models with subject-disjoint held-out identities. Report TAR at specified FAR, false accept/reject, calibration, lighting/pose/domain slices; guard demographic/condition robustness on appropriately authorized evaluation data.

**Acceptance gate:** Secure contract/integration and negative tests, uncertain/fallback handling, reference isolation, realistic model verification. If model not evaluated, software may be `SOFTWARE_VERIFIED / AI_CONTRACT_ONLY`, not real identity verification approved.

### Sprint 14 - Presentation Attack Detection and Media Integrity

Status: In progress; initial unmounted private PAD metadata foundation verified on c0c682d with five focused cases. Actual owning adapters and real attack/model evaluation remain open; no liveness/source-authenticity claim. [Individual record](progress/SPRINT_14.md).

**Objective:** Evaluate face spoof/replay/photo risks without overclaiming liveness.

**Implement:** Modular PAD adapter, policy-appropriate challenge if justified, media/track/device anomaly signals with explicit caveats, uncertainty, confidence and human fallback, protected sensitive data, resource caps, approved attack scenario harness.

**AI track:** Approved genuine/print/screen replay datasets and real attack trials; measure APCER/BPCER/ACER, attack coverage, lighting/camera effects and error costs. Synthetic-only tests insufficient. Webcam source authenticity, virtual-camera injection and deepfakes cannot be categorically prevented by browser/PAD alone.

**Acceptance gate:** Permission/privacy/contract tests, uncertainty and absent-model modes, independently evaluated PAD gates and accessibility fallbacks. No automated identity sanctions.

### Sprint 15 - Person, Mobile Phone, Objects, Tracking and Pose Observation

Status: FOCUSED_LOCAL_SOFTWARE_ACCEPTED (AI_CONTRACT_ONLY); visual observation contracts, forced-RLS persistence, monotonic progression and immutability triggers, batch ingestion/query API, and synthetic CPU inference adapters verified on `feature/antigravity-software` (2026-10-23). Real model training, weights, and benchmark evaluations belong to Codex ML track. [Individual record](progress/SPRINT_15.md).

**Objective:** Reliable modular proctoring observations on webcam-style videos without autonomous disciplinary conclusions.

**Implement:** Person and second-person detection, mobile-phone detection, policy-defined objects, frame timestamping, tracking identities, head pose and appropriate person/hand/phone association, bounded inference, CPU/GPU fallback and model registry integration. Use independent per-task models when appropriate, rather than forcing one architecture. Report uncertainty/unknown ownership and never imply phone ownership without evidence. Forced RLS and database triggers ensure immutability and monotonic progression.

**New AI training:** Clean, licensed, annotated image datasets with realistic webcam conditions, small/occluded phones, desk/hand positions, hard negatives. Real model training, checkpoints, and benchmark evaluations (AP50, AP75, mAP, IDF1) remain assigned to Codex under the dedicated ML track.

**Acceptance:** Software contracts, database triggers, and synthetic CPU test adapters verified; full Alembic roundtrip and RLS enforcement passed. No autonomous cheating determination.

### Sprint 16 - Temporal Behavior / Versioned Monitoring Rules

Status: FOCUSED_LOCAL_SOFTWARE_ACCEPTED (AI_CONTRACT_ONLY); declarative monitoring rules, sliding-window temporal engine, stream interruption detection, forced-RLS persistence, and immutable signal triggers verified on `feature/antigravity-software` (2026-10-23). Real model training, weights, and benchmark evaluations belong to Codex ML track. [Individual record](progress/SPRINT_16.md).

**Objective:** Turn uncertain observations into explainable policy-specific review signals.

**Implement:** Versioned declarative exam rules, multi-frame confirmation, time windows, repeated-person/possible-phone/identity/authorized stream interruption observations, confidence/calibration and cooldown, dedupe, chronology correction for dropped/duplicated/out-of-order frames, policy-scoped thresholds and evidence references. Avoid construing normal gaze, disability-related movements or brief connectivity loss as misconduct. Forced RLS and database triggers ensure signal immutability.

**Acceptance gate:** Deterministic temporal scenarios, missing frame/PTS tests, stream interruption detection, alert storm cooldowns, and explainability passed. Full Alembic roundtrip (0001 through 0017) verified. No autonomous cheating determination.

### Sprint 17 - Incident Lifecycle and Evidence Integrity

Status: NOT STARTED here. [Individual record](progress/SPRINT_17.md).

**Objective:** Correlate observations into trusted, reviewable incident records with chain of custody.

**Implement:** Review-pending incident lifecycle, trusted authenticated AI observation inputs only, policy/model/rule versions, event timeline and recording time correlation, evidence object references/thumbnails/clips where authorized, hashes/manifests/chain of custody, append-only actions, retention/holds, privilege controls, audit and tampering alerts. Client cannot fabricate trusted server incidents.

**Acceptance gate:** Forged observation denial, cross-tenant denial, evidence integrity/tamper detection, immutable finalization, correct video timestamps, legal hold/delete behavior, incident concurrency and reviewer permissions.

### Sprint 18 - Real-Time Assigned-Invigilator Alerts

Status: FOCUSED_LOCAL_SOFTWARE_ACCEPTED on branch feature/antigravity-software. [Individual record](progress/SPRINT_18.md).

**Objective:** Secure, durable and recoverable alert delivery.

**Implement:** Per-assignment authenticated SSE/WebSocket or equivalent delivery, severity and context, acknowledgement, durable history, replay/reconnect catch-up, idempotent retries, deduplication, cooldown/rate limits, queue bounds/backpressure and event audit. No public/global broadcast of alerts.

**Acceptance gate:** Cross-exam and cross-tenant delivery denial, forced-removal behavior, reconnect replay, durable ack, duplicate storms, measured latency at documented load and privacy checks.

### Sprint 19 - Human Review, Decisions, Counterevidence and Appeals

Status: FOCUSED_LOCAL_SOFTWARE_ACCEPTED. [Individual record](progress/SPRINT_19.md).

**Objective:** Give authorized university personnel, not AI, responsibility for adjudicating concerns.

**Implement:** Reviewer queues, protected evidence replay, timestamps/uncertainty/policy versions, dismiss/accept-for-followup/escalate with rationale, reviewer assignments and conflicts of interest, independent supervisory review, student appeal and evidence submission where policy allows, tamper-resistant audit, concurrency controls and role-scope isolation.

**Acceptance gate:** Cross-tenant denial, two-reviewer race protection, access to relevant counterevidence, appeals, audit integrity and benign false-alert cases. Never automatically impose grades/disciplinary sanctions.

### Sprint 20 - Access-Controlled Reports and Operational Analytics

Status: FOCUSED_LOCAL_SOFTWARE_ACCEPTED. [Individual record](progress/SPRINT_20.md).

**Objective:** Accurate institutional reporting that distinguishes AI observations from reviewed outcomes.

**Implement:** Scoped examination/attempt/activity reports, event timelines, human review outcomes, false alarms/connectivity/performance analytics, policy/model versions and uncertainty, secure PDF/CSV exports if required, signed/hash-verifiable report manifests when practical, download expiry/logging, filtering, aggregation and accessibility.

**Acceptance gate:** Tenant/role/report-scope isolation, accurate reconciliation to trusted source records, high-volume export/timeout, no leakage, immutable export audit and no 'confirmed cheating' for unresolved AI flags.

### Sprint 21 - Evidence-Grounded AI Session Intelligence and Q&A

Status: FOCUSED_LOCAL_SOFTWARE_ACCEPTED. [Individual record](progress/SPRINT_21.md).

**Objective:** Provide individual per-attempt session overviews grounded only in actual authorized records.

**Implement:** Per-student session summary with time in exam, connectivity, verification checks, evidence gaps, observed vs reviewed incident counts, timestamped sections, provenance, privacy-safe caching and invalidation, `GENERATE / REGENERATE`, audit and ACL. Evidence-grounded question answering must cite available source facts, reject unsupported requests and respect tenant/student permissions. A deterministic **templated summary** is required as a $0 CPU baseline; distinguish template text from actual LLM/VLM generation. Optional models only if affordable/validated and supported by representative data.

**Acceptance gate:** No hallucinated observations, correct summary arithmetic, evidence links/timecodes, controlled visibility, timeout/caching/invalidation, model-absent fallbacks and user review of uncertain findings.

### Sprint 22 - University SIS/LMS Adapters and Integration

Status: FOCUSED_LOCAL_SOFTWARE_ACCEPTED. [Individual record](progress/SPRINT_22.md).

**Objective:** Controlled external university integration with minimal privilege.

**Implement:** Adapter contracts for roster/schedule/enrollment sync, appropriately approved standards (evaluate LTI 1.3, Moodle, Canvas only if institution supports), signed webhooks/OAuth as appropriate, mapping and conflict reconciliation, bounded retry/outage handling, rollback, audit and manual override. No unintended grade submission or uncontrolled transfer of student records.

**Acceptance gate:** Local fake/sandbox provider contract tests, idempotency and replay protection, tenant mapping, outage recovery and failure isolation. Actual university rollout remains BLOCKED until real institution credentials/approval exist.

### Sprint 23 - Privacy and Biometric/Evidence Lifecycle Governance

Status: FOCUSED_LOCAL_SOFTWARE_ACCEPTED. [Individual record](progress/SPRINT_23.md).

**Objective:** Enforce defensible privacy, retention, deletion and legal holds.

**Implement:** Data inventory/classification, approved notices and policy records, access/export review, data subject request workflow, storage retention and secure destruction (including key destruction when appropriate), legal holds, processing/vendor residency inventory, audit access logs, accessible non-biometric alternatives, privacy impact assessment inputs and data-leak controls.

**Acceptance gate:** Deletion with hold exceptions, access/data export protections, encryption/key handling, unauthorized disclosure denial, policy consistency. Verified via migration 0024, 4 forced-RLS tables (`privacy_policies`, `privacy_legal_holds`, `privacy_dsr_requests`, `privacy_destruction_logs`), crypto-shredding engine, zero cross-domain leaks, 21 unit tests, and 618-test backend regression suite passing.

### Sprint 24 - Reliability, Telemetry, Recovery and Capacity

Status: FOCUSED_LOCAL_SOFTWARE_ACCEPTED. [Individual record](progress/SPRINT_24.md).

**Objective:** Verify operational reliability under realistic synthetic workloads.

**Implement:** Privacy-redacted structured logs, trace IDs, API/media/AI latency, SFU QoS, queues, auth denials, recorder failures, metrics/alarms, health/live/ready checks, encrypted backups and restore drill, disaster recovery, failure injection, reconnect and idempotency, capacity model for bandwidth/CPU/GPU/storage, bounded load suites and P50/P95 measurements.

**Acceptance gate:** Documented backup restore, fault/reconnect recovery, rate/resource limits, synthetic load-test results, measured bottlenecks and honest concurrency limits. Verified via migration 0025, 2 forced-RLS tables (`telemetry_idempotency_records`, `telemetry_snapshots`), `TelemetryEngine` with dynamic alarms, deep subsystem probes (`DatabaseSubsystemProbe`, `RedisSubsystemProbe`, `SFUSubsystemProbe`, `StorageSubsystemProbe`), authenticated AES-256-GCM backup/restore failure drill with bit-for-bit restore verification, hardware-grounded capacity model (honest 20-session limit on 4 GB VRAM / GTX 1650 Ti), 26 telemetry unit tests, and 644-test backend regression suite passing.

### Sprint 25 - Final Hardening, Reproducible Release and FYP Delivery

Status: NOT STARTED here. [Individual record](progress/SPRINT_25.md).

**Objective:** Make a verified local/authorized-staging academic release candidate with full documentation.

**Implement:** Reproducible packaging/containers, pinned dependencies, SBOM and license disclosures, least-privilege container/runtime controls, secrets/TLS/network hardening, threat-model/OWASP testing, migration and rollback, approved DAST against owned staging only, privacy/consent/accessibility/security review, integrated end-to-end exams, inference/incident/video/model-registry tests, capacity report, release notes, troubleshooting/operations instructions and FYP presentation/demo references.

**Docs required:** Finalize the repository `README.md`, per-sprint documents (01–25), model cards, datasets/license registry, GPU training reproducibility, testing evidence, diagrams/screenshots, and `docs/FINAL_PROJECT_IMPLEMENTATION_REFERENCE.md` with results, limitations, academic chapter mapping.

**Acceptance gate:** Applicable unit/integration/browser/security/reliability checks and AI acceptance data actually pass; unresolved blocks stated plainly. Local or explicitly authorized staging deployment may be tested; **production requires separate institutional/security/privacy approval** and cannot be inferred from a demonstration.

## All12 AI work packages

No artifact/metric/model acceptance exists. See [AI integration plan](progress/AI_SPRINT_INTEGRATION_PLAN.md) for owner/dependency mapping; software-contract/model acceptance are separate.

### AI-WP01 - AI Environment and GPU Verification

Status: PLANNED / NOT EVALUATED. Original approved work-package scope:

Implement:

- GPU diagnostics
- Compatible PyTorch environment
- Training folder structure
- Dependency management
- Dataset storage configuration
- Experiment configuration system
- Basic training smoke tests

Acceptance:

Environment verified and reproducible; GPU capability and limitations documented.

### AI-WP02 - Dataset Collection and Processing

Status: PLANNED / NOT EVALUATED. Original approved work-package scope:

Implement:

- New dataset discovery
- Source and license tracking
- Dataset download/import scripts
- Cleaning pipeline
- Annotation validation
- Duplicate detection
- Train/validation/test generation
- Dataset reports
- Data versioning

Acceptance:

Verified data quality and split isolation.

### AI-WP03 - Mobile Phone Detection

Status: PLANNED / NOT EVALUATED. Original approved work-package scope:

Implement:

- Architecture benchmarking
- New model fine-tuning
- Hard-negative training
- Small-phone detection improvements
- Hyperparameter tuning
- Full image-level evaluation
- Full object-detection evaluation
- Webcam video evaluation

Acceptance:

All applicable predefined model and video evaluation gates passed.

### AI-WP04 - Person and Prohibited Object Detection

Status: PLANNED / NOT EVALUATED. Original approved work-package scope:

Implement the actual object classes required by the project's verified monitoring policies.

Evaluate:

- Single person
- Multiple people
- Partial person visibility
- Occlusion
- Webcam angle variation
- Different indoor backgrounds
- Prohibited objects, if required

Acceptance:

Per-class detection gates and independent evaluation passed.

### AI-WP05 - Face Detection and Landmark Estimation

Status: PLANNED / NOT EVALUATED. Original approved work-package scope:

Implement and evaluate:

- Single-face detection
- Multiple-face detection
- Landmark extraction
- Side profiles
- Glasses
- Partial occlusion
- Different lighting

Acceptance:

Suitable detection and localization metrics passed on authorized representative datasets.

### AI-WP06 - Face Verification

Status: PLANNED / NOT EVALUATED. Original approved work-package scope:

Implement authorized identity-verification workflows.

Evaluate:

- Genuine matches
- Impostor comparisons
- Verification thresholds
- False acceptance
- False rejection
- Relevant robustness

Do not store unprotected face embeddings.

Acceptance:

Defined security and verification metrics passed.

### AI-WP07 - Presentation Attack Detection

Status: PLANNED / NOT EVALUATED. Original approved work-package scope:

Implement appropriate face anti-spoofing functionality.

Evaluate:

- Printed-photo attacks
- Screen replay attacks
- Other supported attack categories
- Genuine-user rejection

Acceptance:

Defined APCER/BPCER/ACER and security gates passed.

### AI-WP08 - Tracking and Pose Estimation

Status: PLANNED / NOT EVALUATED. Original approved work-package scope:

Implement:

- Person tracking
- Face tracking where needed
- Head-pose estimation
- Temporal signal analysis
- Tracking stability checks

Avoid equating normal student movement with cheating.

Acceptance:

Tracking, pose and event-level benchmarks passed.

### AI-WP09 - Training Automation and Hyperparameter Optimization

Status: PLANNED / NOT EVALUATED. Original approved work-package scope:

Implement:

- Reusable training orchestration
- Experiment configuration
- Bounded hyperparameter search
- Automatic evaluation
- Comparison reports
- Best-model selection
- Failure categorization
- Rejected-model records
- Resume/recovery support

Never perform unlimited retraining.

Acceptance:

Reproducible training and evaluation pipeline verified.

### AI-WP10 - Model Registry and Export

Status: PLANNED / NOT EVALUATED. Original approved work-package scope:

Implement:

- Model versioning
- Artifact hashes
- Dataset provenance
- Training metadata
- Evaluation report links
- Accepted/rejected status
- Checkpoint backup
- Model rollback
- ONNX export where appropriate
- Export-equivalence testing

Acceptance:

Only validated artifacts can be promoted to approved deployment status.

### AI-WP11 - Secure Backend Integration

Status: PLANNED / NOT EVALUATED. Original approved work-package scope:

Integrate accepted models with existing NeuroProctor services.

Preserve:

- Keycloak authorization
- Session validity
- Tenant isolation
- PostgreSQL RLS
- Audit trail integrity
- LiveKit/SFU media boundaries
- Media authorization
- Evidence access controls
- Privacy requirements

Design authorized inference access rather than bypassing media restrictions.

Do not introduce unauthorized recording or biometric persistence.

Acceptance:

Functional, security and integration tests passed.

### AI-WP12 - Live Webcam Integration and Incident Evaluation

Status: PLANNED / NOT EVALUATED. Original approved work-package scope:

Implement approved real-time inference and monitoring signals.

Evaluate:

- Authorized media capture
- Live model predictions
- Frame processing
- Temporal confirmation
- False alerts
- Multiple-person detection
- Mobile phone detection
- Session expiry
- Reconnection
- Model load failures
- GPU/CPU fallback
- Performance
- Evidence review workflows, when the relevant sprint provides them

Acceptance:

Representative real-time evaluation passed, with remaining privacy and deployment blockers documented.

---

## Dataset/model catalogs, methodology and evaluation

Actual datasets used: NONE; sources/licenses/sample counts/classes/processing/splits/versions: N/A. Actual models/training configs/checkpoints/model cards/exports: NONE. Candidate data is not an actual-used entry; official source/access/license and privacy limits are in AI plan. Old Kaggle results cannot be carried into a current model claim. No unusual EULA is accepted automatically.

Prospective11pipeline: isolated compatible PyTorch/CUDA verified by actual allocation; 4GiB dedicated GTX1650Ti, small smoke and one GPU process; conservative batch1-2/320-416 small detector only after measurement; all memory/time/storage estimates refined before long runs. License initialization weights and distinguish fine-tuning from random-init. Validate class/geometry/provenance/duplicates, freeze source/person/video/session splits, augment train only, validation-only bounded tuning with seed/config/checkpoint/resume/early stopping; seal independent holdout. Record failures rather than endlessly retraining. Actual architecture/hyperparameters/config/epochs/training-time: NOT RECORDED.

Applicable image presence and box accuracy/P/R/F1>=90% gates are distinct from AP50/AP75/mAP/small-object AP. Face verification requires FAR/FRR/TAR/ROC/DET; PAD requires APCER/BPCER/ACER and attack-type evidence; tracking/pose requires identity/pose/occlusion metrics; temporal rules require event P/R/F1/false alerts per hour/missed events/PTS latency/FPS. None is evaluated here. Independent webcam videos with benign gaze/disability/connectivity negatives require consent/rights and independent annotation; public street/object images alone do not validate exam behavior. No universal cheating/deepfake guarantee or automatic penalty.21uses scoped evidence-cited deterministic CPU baseline before any separately evaluated optional model.

## Initial recovery snapshot, challenges and evidence index

This initial snapshot is superseded by the current baseline checkpoint at the top and the Sprint08 verification record.

Initial source/secret checks and one module-boundary pytest passed. Frozen frontend baseline39tests, typecheck and build passed; chunk-size advisory is not a reason for unrelated redesign. A new test reproduced the legacy Socket.IO connection bypassing the Axios disabled guard; sharing the opt-in flag fixed its targeted regression. README/verifier authority references now point to canonical prompt. User master deletion remains preserved. This initial snapshot was superseded by the completed baseline and full Sprint08 verifier:309API/82web/95PG, actual Keycloak/SFU/browser and security PASS onf44c500. At that historical checkpoint human native acceptance was BLOCKED. The later automation directive now governs local software acceptance. See [source-bound results](progress/evidence/SPRINT_08.json).

Evidence: [health](progress/COMPLETED_SPRINTS_HEALTH_AUDIT.md), [pre-development gate](progress/PRE_DEVELOPMENT_VERIFICATION_REPORT.md), [recovery audit](progress/PROJECT_RECOVERY_AUDIT.md), [all25matrix](progress/SPRINT_RECONCILIATION_MATRIX.md), [roadmap](progress/UPDATED_DEVELOPMENT_ROADMAP.md), historical ledger/evidence and each sprint document. Current raw logs: artifacts/recovery; old ignored logs were unavailable on clone. Historical figures: docs/visual-current with dated sprint links; no fresh screenshot assertion. Current configs/data manifests/model cards/evaluation reports do not exist yet.

## Deployment readiness, limits and future research

NOT PRODUCTION READY. No real institutional permission/privacy/legal certification, consented student data, independently accepted vision/biometric model, complete native human permission acceptance or university network/load acceptance. Historical default/forced ICE tests selected relay, not direct ICE; small synthetic media test is not30-stream capacity. Future recording/privacy/evidence/review, independently evaluated models, real authorized LMS, encrypted restore/HA/capacity and release hardening must pass original gates. Ordinary local work is authorized, but remote writes, production, unusual rights, real student data, major driver/OS change, substantial data/weights and longGPUrun require their specific authority.

## FYP chapter and artifact mapping

Introduction/problem/objectives: README overview. Requirements: canonical prompt and25matrix. Design: architecture docs/ADRs, actual database/module/media boundaries. Implementation: each sprint source/feature record. AI methodology: prospective plan until configs/model cards/data exist. Testing/evaluation/results: actual reproducible outputs with historical/fresh distinction. Discussion/limitations: current blocks, failure cases, hardware/domain limits. Conclusion/future work: incomplete stages, no false completion. Diagrams: actual-system Mermaid in README/design docs. Tables: health/reconciliation/dependencies/AI mapping. Figures: dated historical screenshots. Literature citations: NOT RECORDED; do not invent them.

Sprint08 source/lifecycle, actual synthetic media methodology and current acceptance limits are tracked in [Sprint08](progress/SPRINT_08.md). Human native permission cases use the [bounded local runbook](runbooks/capture-permissions.md), independently from mock/synthetic automated results.
