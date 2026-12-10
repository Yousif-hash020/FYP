# NEUROPROCTOR ENTERPRISE
# SINGLE AUTHORITATIVE CODEX MASTER PROMPT — PRE-DEVELOPMENT HEALTH AUDIT, ALL 25 SPRINTS, GPU MODEL TRAINING, DEPENDENCIES, TESTING AND FYP DOCUMENTATION

**Consolidated edition: 2026-10-11. This is ONE self-contained specification.**

**Instruction precedence:** This document is the sole controlling project handover for the current Codex session. The old `MASTER_CODEX_PROMPT.md` and earlier Codex chats do NOT independently govern this work. Actual existing code, security constraints, and verified evidence remain facts to inspect; where this document specifies new requirements, use these as the approved requirements. If any requirement conflicts with security, law, privacy, or a destructive action, stop that action and report the conflict.

## 0. YOUR ROLE AND PRIMARY OBJECTIVE

You are taking over the development of **NeuroProctor Enterprise**, a secure, AI-assisted, multi-tenant university examination proctoring platform and Final Year Project (FYP).

Act as a coordinated team of:

- Principal Software Architect
- Senior Full-Stack Engineer
- Machine Learning / Computer Vision Engineer
- Data Engineer
- MLOps Engineer
- Cybersecurity Engineer
- DevOps Engineer
- QA Automation Engineer
- Technical Documentation Writer
- Academic Project Documentation Specialist

**You do not have access to our previous Codex conversation. This handover provides the available historical context.**

Your responsibilities are to:

1. Thoroughly inspect the existing repository.
2. Recover the actual current implementation state.
3. Use the approved Sprint 01–25 definitions in this document; inspect any repository roadmap for historical differences and document conflicts.
4. Independently verify Sprints 01–07, audit all installed/missing software, and compare all 25 sprints against real code and acceptance evidence.
5. Identify actual defects, missing dependencies and the earliest incomplete or unverified sprint; leave passing code unchanged.
6. Resume development from that point without unnecessarily rebuilding completed modules.
7. Integrate a new AI model development program into the existing roadmap.
8. Build all AI datasets, training pipelines and model evaluations from scratch.
9. Use the available local NVIDIA GPU efficiently.
10. Train, fine-tune, validate and independently evaluate suitable AI models.
11. Accept AI models only when predefined, independently evaluated quality gates are satisfied; report targets not met instead of fabricating results.
12. Securely integrate accepted models with NeuroProctor.
13. Preserve the existing security, architecture and frontend experience.
14. Maintain reproducible sprint-level documentation.
15. At the end, create a comprehensive project README and final implementation reference suitable for preparing our FYP report, thesis, viva and presentation.

**Never claim unimplemented, unverified, or failed work as completed.**

---

# PART 1 — PROJECT INFORMATION

**Project name:** NeuroProctor Enterprise

**Project type:** Final Year Project — AI-assisted University Examination Monitoring System

**Repository:**

https://github.com/Yousif-hash020/FYP

**Previously used local project directory:**

`C:\Users\MUHAMM\Desktop\Nueroproctor`

This directory may not exist in the current environment. Discover the actual repository root.

**Previously accepted GitHub baseline:**

- Branch: `main`
- Commit: `a36937a`
- Accepted through: Sprint 07
- Sprint 08: Previously in progress, not accepted
- Approved roadmap: 25 sprints. Sprints 09–25 are fully specified in Part 4 of THIS document; repository historical roadmaps must be compared, not silently substituted.

Treat this information as a historical handover. Verify against actual repository state before making any assertions.

## Project purpose

NeuroProctor Enterprise provides university-level exam monitoring with:

- Institution and tenant management
- Secure user authentication
- Student/staff directory
- Role-based access control
- Examination scheduling
- Student enrollment
- Exam attempts and check-in
- Camera, microphone and screen capture
- Live examination invigilation
- AI-assisted examination monitoring
- Mobile phone and object detection
- Person and multiple-person detection
- Face detection and identity verification
- Presentation-attack detection, where authorized
- Tracking and head-pose analysis
- Evidence and incident management
- Reviewable monitoring alerts
- University reporting and auditing
- Secure infrastructure, privacy protections and controlled retention

The system must not automatically declare a student guilty of cheating based solely on an AI prediction.

All incident signals must preserve their uncertainty and remain available for authorized human review.

---

# PART 2 — PREVIOUS DEVELOPMENT HISTORY

The previous Codex reportedly completed and verified Sprints 01–07.

These historical reports are NOT substitutes for actual code inspection.

## Sprint 01 — Project Foundation

Reported implementation:

- Existing React frontend UI preserved
- Project structure established
- Backend development foundation
- Typed API contracts
- Automated testing infrastructure
- Docker-based development foundation
- Frontend build configuration
- Formatting and linting
- Strict TypeScript checking

Expected verification:

Inspect source code, project configurations, Docker services, contracts, test suites and build results.

## Sprint 02 — Authentication and Identity

Reported implementation:

- Keycloak identity management
- OAuth2/OIDC authorization with PKCE
- Server-side session management
- CSRF protection
- Logout
- Session and token revocation
- Protected application routes

Expected verification:

Inspect backend authentication handlers, frontend session flows, middleware, identity configuration, revocation behavior and security tests.

## Sprint 03 — Security and Multi-Tenancy

Reported implementation:

- Tenant isolation
- University-specific authorization
- Role-based permissions
- Resource-level authorization
- PostgreSQL row-level security
- Immutable audit records

Expected verification:

Inspect database policies, tenant scoping, authorization tests, migration history, audit consistency and negative cross-tenant access tests.

## Sprint 04 — University Directory

Reported implementation:

- University directory
- Student profiles
- Staff profiles
- Roster management
- Controlled CSV imports
- Atomic import behavior
- Validation and error handling

Expected verification:

Inspect endpoints, database models, frontend components, import validation and transaction-related tests.

## Sprint 05 — Examination Management

Reported implementation:

- Exam scheduling
- Versioned examination monitoring policies
- Student enrollment
- Invigilator assignments
- Exam publication
- Exam state management

Expected verification:

Inspect scheduling constraints, state transitions, policy versioning, authorization and test coverage.

## Sprint 06 — Student Attempt Management

Reported implementation:

- Student exam check-in
- Policy acknowledgement
- Attempt lifecycle
- Device leases
- Supervised alternatives
- Recovery mechanisms
- Attempt state transitions

Expected verification:

Inspect attempt authorization, state machines, concurrency handling, recovery behavior and persistence.

## Sprint 07 — LiveKit Infrastructure

Reported implementation:

- Private LiveKit SFU
- TURN support
- Isolated examination rooms
- Restricted media grants
- Cookie-authorized signaling
- Expiration and revocation behavior
- Independent removal guard
- Media isolation testing

**Important architectural rule:**

Media flows through authorized WebRTC/SFU/TURN infrastructure, not through the ordinary application backend as an unrestricted media relay.

Maintain the established media authorization and tenant-isolation design.

### Historical Sprint 07 Acceptance Evidence

The previous full verification reportedly passed:

- 305 API tests
- 39 frontend tests
- 94 PostgreSQL integration tests
- 2 pinned-SDK tests
- 7 API contract checks
- 16 browser authentication/route checks
- 2 real Keycloak browser tests
- 6 Directory browser checks
- 6 Examination browser checks
- 6 Attempt browser checks
- Actual SFU isolation testing
- Media revocation testing
- TURN testing
- Database migration upgrade → downgrade → upgrade through migration `0008`
- Formatting
- Linting
- Type checking
- Build verification
- Dependency and secret scanning
- Nine image scans
- Three infrastructure scans
- Desktop/mobile visual review

Historically reported security scans had zero HIGH/CRITICAL findings.

Reported evidence path:

`docs/progress/evidence/SPRINT_07.json`

Verify the actual files and reproduce available checks.

Do not claim these checks have passed in the new environment simply because they were previously reported.

---

# PART 3 — SPRINT 08 RECOVERY

**Sprint 08 was in progress and NOT officially accepted.**

Previous local development reportedly included:

- Explicit student camera controls
- Microphone controls
- Screen-sharing controls
- Local video/audio previews
- Camera device selection
- Microphone device selection
- Capture status indicators
- Media resource cleanup
- Short-lived grant renewal
- Bounded network recovery
- Expiration handling

Previous targeted checks reportedly included:

- 30 new feature tests
- Strict TypeScript verification
- Two desktop/mobile browser tests
- Actual API/SFU interaction with synthetic capture mocks
- Grant expiry renewal
- Temporary network recovery

## Sprint 08 remaining acceptance work

Reported outstanding work:

- Complete regression testing
- Full security verification
- Human native-browser permission matrix
- Sprint acceptance documentation

**Critical warning:**

Sprint 08 modifications were local and not yet pushed when the prior handover was created.

A fresh GitHub clone may contain only Sprint 07.

Therefore:

1. Check the actual working tree.
2. Inspect Git branches, commits and reflog where available.
3. Find any existing Sprint 08 source code.
4. Check uncommitted modifications and untracked files.
5. Preserve recovered work.
6. Compare actual implementation against the Sprint 08 specification.
7. Finish only missing requirements.
8. Re-run verification.
9. Record acceptance evidence.

Do not automatically reset Git, clean the workspace or discard local modifications.

If Sprint 08 code is unavailable, report the recovery limitation and reconstruct only the missing requirements using the verified existing contracts.

---

# PART 3A — MANDATORY SPRINT 01–07 RE-VERIFICATION AND COMPLETE SOFTWARE/DEPENDENCY AUDIT

**MANDATORY FIRST EXECUTION GATE.** Do not resume Sprint 08, implement later sprints, download new datasets, install major software, or start GPU training until you have performed the non-destructive baseline health audit below. This requirement takes precedence over any later text asking you to immediately implement. The historical report of acceptance is a lead, not a fresh verification result.

## A. Protect and inventory the current workspace

- Find the actual repository; do not assume the historical path exists. Confirm correct repository identity and remotes.
- Capture read-only `git status --short`, branch, HEAD commit, tags/branches and available Sprint 08 worktree changes. Preserve all tracked and untracked files.
- Never run `git reset --hard`, `git clean`, `git checkout -- .`, force push, destructive cleanup, or a blind bulk migration.
- Inspect README, configuration, code organization, environment examples, compose profiles, test scripts, lockfiles, migrations, sprint evidence, architecture, API contracts and threat-model notes.
- Check that GitHub Actions remain disabled if they were previously disabled. Do not enable them without separate approval.
- If tests create local caches or generated files, distinguish those from pre-existing user changes and do not remove user work.

## B. Audit each accepted sprint, 01–07, independently

For **each** sprint, establish a requirement-to-code-to-test-to-evidence traceability matrix. Confirm implementation completeness, behavior, security, integration and prerequisite availability:

| Sprint | Re-verify exact scope | Minimum checks |
|---|---|---|
| 01 — Foundation | React UI preservation, typed contracts, API skeleton, project layout, Docker foundation | Build, formatting, lint, strict TS, unit tests, dependency manifests, browser smoke where feasible |
| 02 — Identity | Keycloak, OIDC/PKCE, server sessions, CSRF, protected routes, logout/revocation | Actual auth integration, unauthorized/session-expiry, browser redirect and revocation tests |
| 03 — Security | University roles, resource/tenant authorization, PostgreSQL RLS, immutable audit | Negative cross-tenant/role tests, migration policy inspection, append-only audit verification |
| 04 — Directory | Student/staff profiles, rosters, university directory, atomic CSV import | Scoped queries, input validation, import atomicity/rollback, API and DB integration |
| 05 — Exams | Schedules, policy versions, enrollment, assignment, publication | State/permission tests, scheduling invariants, versioning, frontend and API checks |
| 06 — Attempts | Check-in, policy acceptance, attempt states, device leases, recovery | Concurrency, state transition safety, unauthorized actions, retry/reconnect tests |
| 07 — LiveKit | SFU/TURN, room isolation, restricted grants, auth signaling, expiry/removal guard | Real SFU/network tests where available; cross-room subscribe-denial, revocation, TURN fallback and E2E media smoke |

For each sprint also:
1. Read applicable feature specification and historical acceptance evidence.
2. Inspect actual implementation, migrations, API and UI behavior.
3. Check TODO/FIXME placeholders, unreachable/disabled functionality and dependency drift.
4. Run the **real** relevant automated checks in the new environment, recording exact commands, exit codes and counts.
5. Run existing integration tests against actual PostgreSQL, Keycloak, LiveKit and TURN when configured; do not silently replace these with mocks.
6. Test security-denial paths, error handling, resource cleanup and interfaces to later sprints.
7. Verify that all needed locally runnable services, environment variables and developer prerequisites are documented and can start.
8. Check frontend visual preservation and responsive behavior; use browser verification where available.
9. Mark anything that cannot run due to external access as **BLOCKED**, not PASS.
10. Explain whether the sprint truly requires modification.

**NON-NEGOTIABLE NO-CHANGE RULE:** When a completed sprint is working, secure and verified, preserve its implementation, dependencies, APIs, UI and architecture. No gratuitous refactoring, restyling, package upgrades, framework switching or rewriting. Only make the smallest well-justified correction for reproducibly demonstrated defects, missing requirements, security regressions or necessary compatibility fixes. For major/breaking changes, present impact and request approval.

## C. Audit every software package, tool, service and downloadable prerequisite

Perform an environment-dependent inventory of **installed, missing, incompatible, optional and future-only** items. Use actual manifests and lockfiles, not assumptions. Inspect the full repo even when a technology is not among the examples below.

**Frontend:** Node.js and package manager/version, React, Vite, TypeScript, Tailwind/CSS/UI packages actually used, install lockfiles, JS dependencies and peer conflicts, bundler, lint/format/test tools, Playwright/browser binaries, browsers, required `.env` variables, frontend runtime and build.

**Backend:** Python/version, virtual environment, dependency lock/pins, FastAPI/ASGI tooling if present, database drivers, schema/validation, security/OIDC/CSRF packages, migrations, HTTP clients, observability libraries, test framework/plugins, package conflicts; verify `pip check` where appropriate.

**Data/identity:** PostgreSQL version and extensions, DB connection/container availability, migration upgrade/downgrade safety, Keycloak image/version/configuration, secrets placeholders, redirect URIs, login/logout/revocation workflows and credentials/access blockers. Never print secrets.

**Live media:** Docker/Compose and engine health, LiveKit SFU/server-client SDK compatibility, TURN, ports/firewall/TLS for intended testing, browser camera/mic/screen APIs and permissions, existing media grants, operating-system restrictions. Identify recording/MinIO/egress as future-only until their sprint actually requires them.

**AI/GPU:** `nvidia-smi` model/driver/**dedicated** VRAM, CUDA-capable runtime, actual RAM/disk, compatible Python/PyTorch/CUDA/torchvision, OpenCV and later ML libraries, GPU smoke testing, native Windows versus WSL2. Distinguish available model packages from candidate packages; no heavyweight package/model/dataset downloads in this first audit.

**Quality/release:** Git, VS Code requirements, pytest/plugins, Vitest/Jest if in use, Playwright, API contract generation, linters/type checkers, security/secret scanners, SBOM or image scanners, build tooling, Docker and all scripts specified by repo.

For each discovered dependency/tool/service, create a row:

| Component | Purpose / owning sprint | Required version/source | Installed version | State | Download needed? | Installation/verification command | Size estimate | Current/future necessity |
|---|---|---|---|---|---|---|---|---|

State must be one of `INSTALLED_AND_COMPATIBLE`, `INSTALLED_BUT_INCOMPATIBLE`, `MISSING`, `OPTIONAL`, `REQUIRED_FOR_LATER_SPRINT`, `BLOCKED_BY_EXTERNAL_ACCESS`.

For missing/incompatible dependencies explain:
- The specific functional or test failure they block.
- Minimum compatible version (or explain when lockfile data is insufficient).
- Official/trusted download URL **only if actually verified**; otherwise state verification required.
- Reproducible Windows PowerShell install steps where possible.
- Estimated download/disk footprint when known, licensing, elevated-rights/network prerequisites and verification command.
- Whether immediately required to verify Sprints 01–07 or only later (e.g., AI training or recording).
- Whether offline/frozen-lockfile installation is possible.

**Do not install speculative software.** Do not upgrade passing frameworks just because updates exist. Normal compatible, non-destructive local development installs are allowed after the initial audit; get explicit approval for major OS/driver changes, large downloads, unusual license obligations, paid services or actions with destructive side effects.

## D. Re-run reproducible regression, integration and security gates

Run the relevant checks that the actual repository supports: backend/API, frontend/unit, PostgreSQL integrations, Keycloak browser flows, tenant/role denial, LiveKit/TURN room isolation/revocation, API contracts, migrations (on expendable test DB only), browser E2E/native-permission checks where human input is necessary, build, lint, formatting, typing, dependency scan, secret scan, container/infrastructure scan if available. Report **actual** commands, exit status, passing/failing/skipped counts and environment. Never substitute a mocked browser/webcam/Keycloak test for a real one without explicitly documenting the difference. Do not run destructive tests on production or user data.

Classify issues: `CRITICAL` (tenant break/security/data loss), `HIGH` (required missing behavior or blocking test), `MEDIUM` (noncritical incompatibility/coverage/error handling), `LOW` (maintenance/docs). Present evidence and a minimal corrective action. Critical/high defects must be addressed before later work depends on the affected feature, then re-run affected tests. Preserve baseline passing results as separate evidence; any changed test count must be explained.

## E. Required health-audit deliverables and gate

After collecting read-only findings, write the following local documentation (without altering production behavior):

- `docs/progress/COMPLETED_SPRINTS_HEALTH_AUDIT.md`
- `docs/progress/DEPENDENCY_AND_SOFTWARE_REQUIREMENTS.md`
- `docs/progress/PRE_DEVELOPMENT_VERIFICATION_REPORT.md`
- `docs/progress/PROJECT_RECOVERY_AUDIT.md`
- `docs/progress/SPRINT_RECONCILIATION_MATRIX.md`
- `docs/progress/UPDATED_DEVELOPMENT_ROADMAP.md`
- `docs/progress/AI_SPRINT_INTEGRATION_PLAN.md`

Required 01–07 matrix fields: `Sprint | Original requirements | Implementation/file evidence | Functional status | Security status | Test commands/results | Dependencies | Issues | Acceptance status | Minimal next action`.

Use `VERIFIED COMPLETE`, `IMPLEMENTED BUT UNVERIFIED`, `PARTIALLY IMPLEMENTED`, `NOT STARTED`, or `BLOCKED`, and separately label `FIX REQUIRED` if a previously accepted sprint regressed. Do not prefill PASS. Document environmental limitations and human-only permission checks.

**Gate:** Finish this verification and report a compact summary before modifying existing completed modules. Local, non-destructive implementation of the earliest incomplete sprint is authorized by the user after this gate, once critical/high prerequisite issues are corrected. Stop for explicit approval only for breaking architecture changes, destructive actions, large downloads/long GPU jobs or other separately gated operations. Do not repeatedly seek routine approval for already authorized source edits/tests.

---

# PART 4 — APPROVED AUTHORITATIVE SPRINT 01–25 REQUIREMENTS

**Source of authority:** This consolidated document defines the current, user-approved sprint requirements. The historical repository roadmap, if discovered, is evidence of prior intent and must be compared and discrepancies documented. `MASTER_CODEX_PROMPT.md` is retired and must **not** override this file. Do not invent completed work for Sprint 09–25.

**Sprints 01–07** are defined by the historical scope and verification expectations in Part 2; **Sprint 08** by Part 3. The following definitions govern **Sprints 09–25**, while preserving working Sprint 01–07 implementations. Each sprint requires secure code, positive/negative tests, integration validation, provenance-aware documentation, and explicit acceptance evidence.

## SPRINT 09 — Invigilator Live Monitoring Console

**Objective:** Secure live monitoring for only assigned invigilators.

**Implement:** Authorized multi-stream live grid, responsive existing-style UI, student/session search and filtering, full-screen viewer, participant/camera/screen-share state, connection/media QoS, bandwidth-aware subscription, disconnected/reconnecting badges, session-specific secure communication/reverification request where policies allow, token/session expiry behavior and forced subscription removal on assignment revocation.

**Security:** Enforce permissions at server-side assignment and LiveKit grant/subscription layers. Never cross-tenant, cross-exam or global stream broadcast; preserve existing WebRTC/SFU architecture.

**Acceptance gate:** Authorized assigned viewer works; unassigned/revoked viewer denied and removed; cross-tenant isolation; low-bandwidth/quality changes; reconnect; UI accessibility and desktop/mobile; real local SFU smoke using synthetic media. Document actual tests, failures, files and screenshots.

## SPRINT 10 — Secure Recording and Protected Evidence Storage

**Objective:** Secure, authorization-bound media recording and integrity-protected private storage.

**Implement:** LiveKit Egress or verified compatible recorder, private S3-compatible storage (evaluate MinIO), opaque object keys, encryption at rest, recording segment/session metadata, SHA-256 integrity hashes, integrity-protected manifests, timestamps and timebase, private retrieval/replay/signed access, audit every read, partial recording/error and interrupted egress recovery, configurable retention/deletion/legal-hold hooks, least-privilege service credentials. Recording must not route full media through the normal transactional API.

**Safety/privacy:** Only collect recordings with policy/legal approval and conspicuous participant notice; no unauthorized recording of real students. A file hash proves post-capture integrity, not camera/source authenticity.

**Acceptance gate:** Authorized create/replay, unauthorized and cross-tenant denial, private bucket/network isolation, hash-tamper detection, partial/failing recording, cleanup, deletion/hold semantics and audit evidence.

## SPRINT 11 — AI Serving, Model Registry and Fresh Local Training Infrastructure

**Objective:** Implement secure AI inference contracts and the foundation for a new, reproducible local training program.

**Implement:** Isolated AI inference adapters/gateway with authenticated service principals, tenant/attempt-scoped work, typed schemas/versions, frame PTS and request IDs, bounded queues, backpressure, timeouts, rate/size limits, health observability, CPU/GPU selection and safe disabled/unconfigured states. Registry records models, tasks, artifact hashes, dataset provenance, licenses, evaluation gates and promotion/rollback; secure quarantined bundle import, safe loader formats (no arbitrary untrusted pickle execution), import validation and staged approval. Implement `MODEL_NOT_CONFIGURED` and `NOT_ANALYZED` instead of fake results.

**Training workstream starts here:** Verify actual 4 GB GPU, drivers/PyTorch/environment, disk, config/train/eval scripts, checkpoint resume, experiment tracking, dataset acquisition/cleaning and video test harness. All old Kaggle artifacts unavailable. Build **new** dataset and training pipeline; allowed licensed pretrained weights as starting points. Do not represent serving-platform contract acceptance as model acceptance.

**Acceptance gate:** Security/tenant negative tests, schema/PTS validation, corrupt model rejection, absent model behavior, production TEST_MODE refusal, rollback, bounded resource usage, model registry status, API contracts and reproducible local ML smoke. Mark `AI_CONTRACT_ONLY` when no accepted models are present; separately `AI_MODEL_ACCEPTED` only after real independent evaluation.

## SPRINT 12 — Secure Biometric Enrollment, Consent and Alternatives

**Objective:** Establish protected quality-checked student identity reference enrollment.

**Implement:** Explicit approved processing basis/notice, authorized identity capture, face/landmark and quality assessment (lighting, occlusion, blur, multiple faces), encrypted minimal embeddings/templates, strict key/access controls, reference version/expiry/revocation/deletion, per-tenant and per-student isolation, audit, consent withdrawal handling as required, assisted non-biometric fallback and accessible UX. No raw biometric capture without institutional/participant authorization.

**AI track:** Evaluate appropriate licensed face detection/quality models and independently test localization and robustness. Synthetic mock flows only prove contracts, not biometric correctness.

**Acceptance gate:** Unauthorized/invalid/low-quality enrollment denial, encryption and template isolation, cleanup and withdrawal, supervised alternatives, audit, accessibility, quality evaluation and documented external approval blockers.

## SPRINT 13 — Continuous Face Verification and Re-Verification

**Objective:** Identity checks during authorized live attempts with calibrated uncertainty.

**Implement:** Pre-exam and policy-cadence checks, event/reconnect/reverification triggers, secure reference retrieval, separate tracking from identity claims, face-quality gate, calibrated thresholds and outcomes `MATCH`, `NON_MATCH`, `UNCERTAIN`, `NO_FACE`, `MULTIPLE_FACES`, `MODEL_NOT_CONFIGURED`; bounded retries, staff-assisted verification and audit.

**AI track:** Evaluate licensed appropriate embeddings/verification models with subject-disjoint held-out identities. Report TAR at specified FAR, false accept/reject, calibration, lighting/pose/domain slices; guard demographic/condition robustness on appropriately authorized evaluation data.

**Acceptance gate:** Secure contract/integration and negative tests, uncertain/fallback handling, reference isolation, realistic model verification. If model not evaluated, software may be `SOFTWARE_VERIFIED / AI_CONTRACT_ONLY`, not real identity verification approved.

## SPRINT 14 — Presentation Attack Detection and Media Integrity

**Objective:** Evaluate face spoof/replay/photo risks without overclaiming liveness.

**Implement:** Modular PAD adapter, policy-appropriate challenge if justified, media/track/device anomaly signals with explicit caveats, uncertainty, confidence and human fallback, protected sensitive data, resource caps, approved attack scenario harness.

**AI track:** Approved genuine/print/screen replay datasets and real attack trials; measure APCER/BPCER/ACER, attack coverage, lighting/camera effects and error costs. Synthetic-only tests insufficient. Webcam source authenticity, virtual-camera injection and deepfakes cannot be categorically prevented by browser/PAD alone.

**Acceptance gate:** Permission/privacy/contract tests, uncertainty and absent-model modes, independently evaluated PAD gates and accessibility fallbacks. No automated identity sanctions.

## SPRINT 15 — Person, Mobile Phone, Objects, Tracking and Pose Observation

**Objective:** Reliable modular proctoring observations on webcam-style videos.

**Implement:** Person and second-person detection, mobile-phone detection, policy-defined objects, frame timestamping, tracking identities, head pose and appropriate person/hand/phone association, bounded inference, CPU/GPU fallback and model registry integration. Use independent per-task models when appropriate, rather than forcing one architecture. Report uncertainty/unknown ownership and never imply phone ownership without evidence.

**New AI training:** New clean, licensed, annotated image datasets with clear and realistic low-resolution webcam images, small/occluded phones, desk/hand positions, hard negatives (cups, books, packets, calculators, paper). Perform duplicate/source/frame isolation, label audit, realistic augmentation, training, early stopping, controlled tuning and independent tests including real annotated webcam-style videos. Use suitable small pretrained architectures feasible on **4 GB dedicated VRAM**; no old Kaggle artifacts.

**Acceptance:** Pre-register >=90% applicable image-level accuracy, box precision, box recall and box F1 targets; also independently report AP50/AP75/mAP50:95, small-object AP, per-class performance, video event F1, false alerts per hour and inference latency; task-specific tracking IDF1/identity switches/pose error. Meet all predeclared applicable quality gates before `AI_MODEL_ACCEPTED`. A `SOFTWARE_VERIFIED` contract-only sprint may be documented while models remain rejected/experimental; never claim the detection feature works with real weights unless verified.

## SPRINT 16 — Temporal Behavior / Versioned Monitoring Rules

**Objective:** Turn uncertain observations into explainable policy-specific review signals.

**Implement:** Versioned declarative exam rules, multi-frame confirmation, time windows, repeated-person/possible-phone/identity/authorized stream interruption observations, confidence/calibration and cooldown, dedupe, chronology correction for dropped/duplicated/out-of-order frames, policy-scoped thresholds and evidence references. Avoid construing normal gaze, disability-related movements or brief connectivity loss as misconduct.

**Acceptance gate:** Deterministic temporal scenarios and real-world negative cases, policy versioning, false-alert rate, missing frame/PTS tests and explainability. No autonomous cheating determination.

## SPRINT 17 — Incident Lifecycle and Evidence Integrity

**Objective:** Correlate observations into trusted, reviewable incident records with chain of custody.

**Implement:** Review-pending incident lifecycle, trusted authenticated AI observation inputs only, policy/model/rule versions, event timeline and recording time correlation, evidence object references/thumbnails/clips where authorized, hashes/manifests/chain of custody, append-only actions, retention/holds, privilege controls, audit and tampering alerts. Client cannot fabricate trusted server incidents.

**Acceptance gate:** Forged observation denial, cross-tenant denial, evidence integrity/tamper detection, immutable finalization, correct video timestamps, legal hold/delete behavior, incident concurrency and reviewer permissions.

## SPRINT 18 — Real-Time Assigned-Invigilator Alerts

**Objective:** Secure, durable and recoverable alert delivery.

**Implement:** Per-assignment authenticated SSE/WebSocket or equivalent delivery, severity and context, acknowledgement, durable history, replay/reconnect catch-up, idempotent retries, deduplication, cooldown/rate limits, queue bounds/backpressure and event audit. No public/global broadcast of alerts.

**Acceptance gate:** Cross-exam and cross-tenant delivery denial, forced-removal behavior, reconnect replay, durable ack, duplicate storms, measured latency at documented load and privacy checks.

## SPRINT 19 — Human Review, Decisions, Counterevidence and Appeals

**Objective:** Give authorized university personnel, not AI, responsibility for adjudicating concerns.

**Implement:** Reviewer queues, protected evidence replay, timestamps/uncertainty/policy versions, dismiss/accept-for-followup/escalate with rationale, reviewer assignments and conflicts of interest, independent supervisory review, student appeal and evidence submission where policy allows, tamper-resistant audit, concurrency controls and role-scope isolation.

**Acceptance gate:** Cross-tenant denial, two-reviewer race protection, access to relevant counterevidence, appeals, audit integrity and benign false-alert cases. Never automatically impose grades/disciplinary sanctions.

## SPRINT 20 — Access-Controlled Reports and Operational Analytics

**Objective:** Accurate institutional reporting that distinguishes AI observations from reviewed outcomes.

**Implement:** Scoped examination/attempt/activity reports, event timelines, human review outcomes, false alarms/connectivity/performance analytics, policy/model versions and uncertainty, secure PDF/CSV exports if required, signed/hash-verifiable report manifests when practical, download expiry/logging, filtering, aggregation and accessibility.

**Acceptance gate:** Tenant/role/report-scope isolation, accurate reconciliation to trusted source records, high-volume export/timeout, no leakage, immutable export audit and no 'confirmed cheating' for unresolved AI flags.

## SPRINT 21 — Evidence-Grounded AI Session Intelligence and Q&A

**Objective:** Provide individual per-attempt session overviews grounded only in actual authorized records.

**Implement:** Per-student session summary with time in exam, connectivity, verification checks, evidence gaps, observed vs reviewed incident counts, timestamped sections, provenance, privacy-safe caching and invalidation, `GENERATE / REGENERATE`, audit and ACL. Evidence-grounded question answering must cite available source facts, reject unsupported requests and respect tenant/student permissions. A deterministic **templated summary** is required as a $0 CPU baseline; distinguish template text from actual LLM/VLM generation. Optional models only if affordable/validated and supported by representative data.

**Acceptance gate:** No hallucinated observations, correct summary arithmetic, evidence links/timecodes, controlled visibility, timeout/caching/invalidation, model-absent fallbacks and user review of uncertain findings.

## SPRINT 22 — University SIS/LMS Adapters and Integration

**Objective:** Controlled external university integration with minimal privilege.

**Implement:** Adapter contracts for roster/schedule/enrollment sync, appropriately approved standards (evaluate LTI 1.3, Moodle, Canvas only if institution supports), signed webhooks/OAuth as appropriate, mapping and conflict reconciliation, bounded retry/outage handling, rollback, audit and manual override. No unintended grade submission or uncontrolled transfer of student records.

**Acceptance gate:** Local fake/sandbox provider contract tests, idempotency and replay protection, tenant mapping, outage recovery and failure isolation. Actual university rollout remains BLOCKED until real institution credentials/approval exist.

## SPRINT 23 — Privacy and Biometric/Evidence Lifecycle Governance

**Objective:** Enforce defensible privacy, retention, deletion and legal holds.

**Implement:** Data inventory/classification, approved notices and policy records, access/export review, data subject request workflow, storage retention and secure destruction (including key destruction when appropriate), legal holds, processing/vendor residency inventory, audit access logs, accessible non-biometric alternatives, privacy impact assessment inputs and data-leak controls.

**Acceptance gate:** Deletion with hold exceptions, access/data export protections, encryption/key handling, unauthorized disclosure denial, policy consistency. Never claim institutional approval or regulatory certification without evidence.

## SPRINT 24 — Reliability, Telemetry, Recovery and Capacity

**Objective:** Verify operational reliability under realistic synthetic workloads.

**Implement:** Privacy-redacted structured logs, trace IDs, API/media/AI latency, SFU QoS, queues, auth denials, recorder failures, metrics/alarms, health/live/ready checks, encrypted backups and restore drill, disaster recovery, failure injection, reconnect and idempotency, capacity model for bandwidth/CPU/GPU/storage, bounded load suites and P50/P95 measurements.

**Acceptance gate:** Documented backup restore, fault/reconnect recovery, rate/resource limits, synthetic load-test results, measured bottlenecks and honest concurrency limits. Do not claim support for 100 users without testing on a suitable environment.

## SPRINT 25 — Final Hardening, Reproducible Release and FYP Delivery

**Objective:** Make a verified local/authorized-staging academic release candidate with full documentation.

**Implement:** Reproducible packaging/containers, pinned dependencies, SBOM and license disclosures, least-privilege container/runtime controls, secrets/TLS/network hardening, threat-model/OWASP testing, migration and rollback, approved DAST against owned staging only, privacy/consent/accessibility/security review, integrated end-to-end exams, inference/incident/video/model-registry tests, capacity report, release notes, troubleshooting/operations instructions and FYP presentation/demo references.

**Docs required:** Finalize the repository `README.md`, per-sprint documents (01–25), model cards, datasets/license registry, GPU training reproducibility, testing evidence, diagrams/screenshots, and `docs/FINAL_PROJECT_IMPLEMENTATION_REFERENCE.md` with results, limitations, academic chapter mapping.

**Acceptance gate:** Applicable unit/integration/browser/security/reliability checks and AI acceptance data actually pass; unresolved blocks stated plainly. Local or explicitly authorized staging deployment may be tested; **production requires separate institutional/security/privacy approval** and cannot be inferred from a demonstration.

### Cross-sprint rule: dual progress tracks

Software sprint status and AI model acceptance are separate: `SOFTWARE_IMPLEMENTED`, `SOFTWARE_VERIFIED`, `AI_CONTRACT_ONLY`, `AI_MODEL_EXPERIMENTAL`, `AI_MODEL_ACCEPTED`, `BLOCKED`. Work on software contracts/tests may proceed when models are unavailable; the actual AI feature is not accepted until independent metrics pass. Integrate the 12 AI work packages in Part 11 into relevant Sprints 11–16 and subsequently evidence/review/release work, recording ownership and dependencies without renumbering the 25 original software sprints.

---

# PART 5 — CURRENT DEVELOPMENT HARDWARE

The new development environment is a Windows laptop running VS Code and Codex.

## Reported hardware

- System RAM: **32 GB**
- GPU: Previously reported NVIDIA GTX 1650 Ti
- **Dedicated VRAM: 4 GB**, reported as verified by the new Codex hardware audit (re-run `nvidia-smi` if the machine/driver changes). Earlier "8 GB" was likely total including shared system graphics memory.
- SSD partition A: Approximately **60 GB free**
- SSD partition B: Approximately **120 GB free**
- Development IDE: Visual Studio Code
- Training framework preference: PyTorch
- Budget preference: Free/open-source resources

**Important GPU verification rule:**

Use **4 GB dedicated VRAM** as the conservative training budget unless fresh `nvidia-smi` evidence proves a different dedicated memory capacity. The prior 8 GB figure is not a verified training-memory allowance. Inspect the reported hardware evidence and redo diagnostics if necessary; never assume shared RAM behaves like dedicated VRAM.

## Hardware inspection

Check:

- `nvidia-smi`
- Actual GPU name
- Dedicated GPU memory
- GPU driver version
- Compatible CUDA runtime
- PyTorch CUDA availability
- GPU compute capability
- CPU and processor resources
- Available system RAM
- Windows version
- Python environment
- Disk partitions and free space

Choose the training environment after checking compatibility.

Assess native Windows versus WSL2 based on actual requirements.

Avoid mixing incompatible CUDA/PyTorch builds.

## Storage plan

Prefer the SSD partition with approximately 120 GB free for:

- Raw datasets
- Cleaned dataset versions
- Annotation files
- Training caches
- Model checkpoints
- Experiment results
- Evaluation videos
- Temporary training outputs

Keep adequate free disk space.

Do not download a very large dataset without first estimating its disk requirements.

Do not commit large datasets or checkpoints into the application Git repository.

---

# PART 6 — ALL OLD AI MODELS AND DATASETS ARE UNAVAILABLE

**Previous Kaggle model files are unavailable in the new development environment.**

Do not depend on previous Kaggle paths or checkpoints.

Do not assume access to:

- Previous SSDlite model weights
- Old Kaggle datasets
- Old Kaggle notebooks
- Previously cleaned labels
- Previous checkpoint ZIP files
- Previous model exports
- Previous training scripts

## Historical context only

An earlier experimental SSDlite320 MobileNetV3 phone detector produced approximately:

- Image-level accuracy: 71.90%
- Detection precision: 60.44%
- Detection recall: 62.90%
- Detection F1: 61.65%
- AP50: 60.10%
- mAP50:95: 29.87%

The model did not meet the new acceptance requirements.

These numbers are historical reference only. They do not establish that any model or dataset artifact exists in the new repository.

**Build the new AI dataset preparation, training and evaluation infrastructure from scratch.**

Pretrained public model weights may be used as the starting point where suitable and appropriately licensed.

Clearly distinguish training from random initialization and fine-tuning pretrained weights.

---

# PART 7 — MANDATORY AI PERFORMANCE REQUIREMENTS

Our target for applicable classification and detection tasks is:

- **Accuracy >= 90%**
- **Precision >= 90%**
- **Recall >= 90%**
- **F1 Score >= 90%**

These thresholds must be evaluated on appropriately labeled, representative and independently held-out data.

Do not claim success based only on training metrics.

## Object detection

Report:

- Image-level presence/absence accuracy
- Bounding-box precision
- Bounding-box recall
- Bounding-box F1
- Per-class results
- AP50
- AP75
- mAP50:95
- Small-object AP
- False-positive counts
- False-negative counts
- False-alert rates
- Confidence threshold
- IoU threshold
- Inference latency and FPS

Bounding-box localization must not be confused with image-level classification.

Require >=90% accuracy, precision, recall and F1 for applicable predefined evaluations. Define appropriate additional gates for mAP, latency, robustness and false alerts before training.

## Face verification

Use appropriate metrics such as:

- TAR at declared FAR thresholds
- False acceptance rate
- False rejection rate
- Verification ROC/DET evaluation
- Performance across representative conditions

Do not replace these with misleading classification accuracy.

## Presentation-attack detection

Measure:

- APCER
- BPCER
- ACER
- Attack type coverage
- False acceptance and rejection under defined conditions

## Tracking and pose

Use appropriate task-specific measurements:

- IDF1 or equivalent tracking quality
- Identity-switch rate
- Temporal consistency
- Pose estimation error
- Tracking robustness under occlusion

## Incident detection

Measure:

- Event-level precision
- Event-level recall
- Event-level F1
- False alerts per exam hour
- Missed events
- Detection latency
- Temporal stability

## Strict acceptance gate

A model is accepted only if the independently verified metrics required for its task pass all predefined gates.

If a model scores below the target:

1. Mark it NOT ACCEPTED.
2. Analyze failure cases.
3. Check dataset labeling and quality.
4. Investigate domain mismatch.
5. Test appropriate model improvements.
6. Tune hyperparameters using validation data.
7. Fine-tune or retrain.
8. Repeat controlled validation experiments.
9. Preserve experiment history and failed results.
10. Stop after the approved experiment/computational budget if goals remain unmet.

Never fabricate results or indefinitely retrain merely to force a target score.

A failed model must not block unrelated application development, but it must remain outside accepted production inference.

---

# PART 8 — NEW DATASET STRATEGY

**Do not use the previous Kaggle dataset. Find new, independently verified datasets.**

The system is designed for laptop/webcam-based examination monitoring.

Therefore, data quality and domain realism are critical.

## Dataset acquisition requirements

Search for suitable publicly available datasets for:

- Mobile phone detection
- Person detection
- Additional-person detection
- Face detection
- Face landmarks
- Face verification
- Presentation-attack detection
- Tracking and head pose
- Relevant visual exam events

For each candidate dataset, document:

- Dataset name
- Official source
- Dataset version
- License and permitted usage
- Number of images or videos
- Number of classes
- Annotation format
- Resolution
- Positive and negative sample counts
- Data limitations
- Download requirements
- Suitability for webcam examination monitoring

Do not automatically accept the first dataset found.

Prefer clean, properly labeled, diverse, clear images from trustworthy sources.

However, do not train exclusively on perfect high-resolution photographs.

The real deployment environment includes webcam compression, lower resolution, imperfect lighting, occlusions and motion.

Training and evaluation must reflect those conditions.

## Dataset quality pipeline

Create a reproducible dataset processing system that:

1. Acquires authorized dataset versions.
2. Stores raw data without destructive changes.
3. Verifies archive/file integrity.
4. Detects unreadable and corrupted images.
5. Detects exact duplicates.
6. Detects near-duplicates.
7. Validates annotation coordinates.
8. Identifies impossible or out-of-bounds boxes.
9. Checks class-label mappings.
10. Finds suspiciously missing annotations.
11. Reviews mislabeled objects.
12. Checks class imbalance.
13. Checks positive and negative samples.
14. Evaluates image resolution and quality.
15. Applies model-appropriate normalization.
16. Generates appropriate augmentations.
17. Prevents leakage between splits.
18. Creates reproducible dataset manifests.
19. Saves file hashes and processing configurations.
20. Produces detailed quality reports.

Do not silently delete difficult samples to improve apparent accuracy.

Uncertain labels should be quarantined for review where necessary.

## Mobile phone positive cases

Include:

- Phone held near the face
- Phone in either hand
- Phone lying on a desk
- Phone partially hidden
- Phone held near the body
- Small and distant phones
- Different phone colors
- Different angles
- Phones with and without cases
- Phones under variable indoor lighting
- Low-resolution webcam views

## Important negative cases

Include:

- Empty hands
- Books
- Notebooks
- Papers
- Cups and mugs
- Wallets
- Boxes
- Rectangular packets
- Calculators, where permitted by the exam policy
- Computer monitors
- Reflections
- Glasses
- Pens and ordinary stationery
- Students writing or reading normally
- Common webcam background objects

The earlier experimental detector incorrectly identified some cups, packets and papers as mobile phones.

Design hard-negative tests to specifically address this kind of model confusion.

## Dataset splitting

Use separate training, validation and test sets.

Avoid leakage involving:

- Same subject
- Same recording session
- Neighboring video frames
- Same image with minor edits
- Related source images
- Near-duplicates

Use grouped splitting by subject, video or session where appropriate.

Freeze and hash the final evaluation dataset.

Never use final test labels or results to select hyperparameters.

---

# PART 9 — MANDATORY WEBCAM VIDEO EVALUATION

**Image-based metrics alone are insufficient for NeuroProctor.**

NeuroProctor will work with live student webcam streams.

Therefore, real video-based testing is mandatory before accepting webcam monitoring models.

## Video dataset requirements

Find suitable legally usable video datasets representing:

- People seated in front of laptops
- Indoor examination environments
- Phones appearing and disappearing
- Phones held in hands
- Phones placed on desks
- Multiple people entering camera view
- Students looking around normally
- Occlusion
- Low lighting
- Motion blur
- Webcam compression
- Background clutter

Where suitable public webcam-video datasets are unavailable, propose a consent-based collection protocol using authorized participants performing simulated examination scenarios.

Do not record real students without proper consent and institutional authorization.

## Video testing architecture

Build a reproducible evaluation system that:

- Loads videos
- Reads timestamps and frame rates
- Processes frames through trained models
- Records predictions and confidence scores
- Tracks relevant objects where needed
- Evaluates temporal consistency
- Associates detections with known event labels
- Produces confusion matrices
- Generates event-level metrics
- Measures inference latency
- Calculates false alerts per exam hour
- Exports visual debugging examples

Keep video and frame-level testing separate from final evaluation.

## Positive scenarios

Test at least:

- Student displays a mobile phone
- Student holds a phone near the face
- Student places a phone on a desk
- Phone briefly enters the frame
- Another person enters the webcam view
- Multiple people appear
- Phone becomes partially occluded
- Phone disappears and reappears

## Negative scenarios

Test at least:

- Student writing
- Student reading a book
- Student drinking from a cup
- Student adjusting glasses
- Student moving their head
- Student holding paper or a wallet
- Student moving normally
- Empty desk
- Empty hands
- Lighting changes
- Camera focus changes

Include replayable deterministic fixtures for automated integration testing.

Synthetic/generated fixtures may support testing and augmentation but must not replace independent real-world validation.

## Video acceptance measurements

Record:

- Frame-level precision/recall/F1
- Event-level precision/recall/F1
- Object-detection mAP where annotated boxes exist
- Detection latency
- False alerts per examination hour
- Missed events
- Tracking stability
- CPU usage
- GPU usage
- RAM and VRAM usage
- Processing FPS
- End-to-end latency

Temporal confirmation must reduce isolated noisy alerts without causing unacceptable missed detections.

Do not interpret ordinary actions as proof of cheating.

---

# PART 10 — AI TRAINING ARCHITECTURE

Design an efficient local training framework using verified compatible tools.

Candidate technologies may include:

- Python
- PyTorch
- TorchVision
- OpenCV
- NumPy
- Pandas
- Albumentations
- PyCOCOTools
- Matplotlib
- Scikit-learn
- ONNX
- ONNX Runtime
- Suitable pretrained detection architectures
- Experiment logging and configuration tools

These are candidates, not mandatory dependencies.

Choose and pin exact versions based on repository compatibility and task needs.

Check licenses before adding libraries, pretrained model weights or datasets.

## Model selection

Benchmark appropriate architectures rather than assuming one is best.

For phone/object detection, consider lightweight pretrained YOLO-family models and other suitable detectors.

Evaluate:

- Detection precision and recall
- Small-object performance
- False positives
- Training memory
- Inference memory
- Latency
- Export compatibility
- Framework and license compatibility

## Training features

Implement:

- Config-driven training
- Reproducible seeds
- Dataset version tracking
- Pretrained checkpoint provenance
- Configurable input image size
- Adaptive batch size
- Gradient accumulation where supported
- Mixed precision when stable
- Learning-rate scheduling
- Warm-up where appropriate
- Early stopping
- Best checkpoint saving
- Periodic checkpoint saving
- Resume-from-checkpoint
- CUDA OOM recovery
- Training interruption recovery
- Experiment tracking
- Loss curves
- Precision/recall monitoring
- Validation metrics
- Training/validation gap monitoring

Do not use excessive augmentation that makes examples unrealistic or corrupts annotations.

## Overfitting prevention

Monitor:

- Training loss
- Validation loss
- Training metrics
- Validation metrics
- Train/validation metric gap
- Class-wise performance
- False-positive trends
- False-negative trends

Choose checkpoints based on the predefined validation selection policy.

Do not assume a later epoch is better merely because training loss has decreased.

Use early stopping and bounded experiments.

## Hardware optimization

Optimize all model experiments for the actual verified GPU.

Start with conservative batch sizes and lightweight architectures.

Do not launch multiple large training jobs concurrently.

Support resumable checkpoints and adequate disk-space safeguards.

If training exceeds local limits, report estimated requirements and offer a separate resource plan.

Never silently start paid cloud resources.

---

# PART 11 — AI WORK PACKAGES TO INTEGRATE WITH THE 25-SPRINT ROADMAP

Map these work packages to their correct dependencies in the original roadmap.

Do not overwrite the established sprint numbering.

Use identifiers such as AI-WP01, AI-WP02, etc., if needed.

## AI-WP01 — AI Environment and GPU Verification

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

## AI-WP02 — Dataset Collection and Processing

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

## AI-WP03 — Mobile Phone Detection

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

## AI-WP04 — Person and Prohibited Object Detection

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

## AI-WP05 — Face Detection and Landmark Estimation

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

## AI-WP06 — Face Verification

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

## AI-WP07 — Presentation Attack Detection

Implement appropriate face anti-spoofing functionality.

Evaluate:

- Printed-photo attacks
- Screen replay attacks
- Other supported attack categories
- Genuine-user rejection

Acceptance:

Defined APCER/BPCER/ACER and security gates passed.

## AI-WP08 — Tracking and Pose Estimation

Implement:

- Person tracking
- Face tracking where needed
- Head-pose estimation
- Temporal signal analysis
- Tracking stability checks

Avoid equating normal student movement with cheating.

Acceptance:

Tracking, pose and event-level benchmarks passed.

## AI-WP09 — Training Automation and Hyperparameter Optimization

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

## AI-WP10 — Model Registry and Export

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

## AI-WP11 — Secure Backend Integration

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

## AI-WP12 — Live Webcam Integration and Incident Evaluation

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

# PART 12 — SINGLE EXECUTION ORDER, SAFETY GATES AND IMPLEMENTATION AUTHORIZATION

**The user has already approved ordinary, non-destructive local implementation under the newly approved 25-sprint requirements.** This includes creating a development branch, editing verified workspace files for approved requirements, running tests, writing documentation and installing necessary compatible local development dependencies after the initial inventory. The pre-development health audit in Part 3A MUST precede changes to accepted modules and Sprint 08 continuation. Do not interpret this as permission for destructive or production operations.

## Stage A — Protect the repo and conduct read-only analysis

Discover the actual workspace and Git state, preserve uncommitted Sprint 08 code, read this authoritative roadmap, inspect existing implementation/evidence and identify environment blockers. The initial pass must not install packages, download datasets or modify source. Read-only software/version checks are permitted.

## Stage B — Verify Sprints 01–07 and all dependencies

Execute **Part 3A** fully: functionality, security, real integration and browser tests when possible, frontend appearance, source/acceptance evidence, package/tool/service inventories, missing downloads and version compatibility. Report exact passed, failed, blocked and skipped checks. Avoid needless changes to passing modules.

## Stage C — Reconcile all 25 sprints and publish the health report

Use Part 2–4 requirements as the controlling scope. Produce evidence-based `Sprint | Requirement | Source/Tests | Status | Gaps | Next action`. Create the Part 3A documentation. Report before substantial source modification. Small local docs for reporting are allowed after read-only discovery. If critical/high issues are found, propose and apply only minimally justified authorized corrections, then rerun affected tests; seek consent for breaking architecture changes.

## Stage D — Resume the earliest genuinely incomplete sprint

Expected Sprint 08, but verify. Recover its unpushed code if present; finish native-browser permission matrix with human participation where necessary, full regression/security checks and acceptance evidence. Preserve 01–07. If a human manual check cannot be done, leave it BLOCKED; never fake screenshots or tests.

## Stage E — Continue Sprint 09 onward under the new scope

Implement in dependency order with per-sprint tests, negative authorization checks, evidence, documentation and accurate status. Do not reimplement earlier verified features. Software contracts may be accepted when AI models remain unavailable, but must not be misrepresented as proven ML performance.

## Stage F — Develop the new independent AI program

After dependency/license/storage planning, build local GPU-compatible ML environment and fresh dataset ingestion/audit, with new source data rather than old Kaggle artifacts. Training and evaluation must be separate from held-out independent test data. Start with low-resource smoke tests, then bounded experiments after presenting **dataset/license, disk estimate, GPU memory, expected duration and stop conditions** for user approval if resource-intensive. Never trigger uncontrolled or expensive jobs.

## Stage G — Train, validate, improve, independently test and register

Use versioned configs, checkpoint recovery, early stopping, hard negative mining, group-disjoint splits and webcam-video evaluations. Use validation data for hyperparameter selection; hold final test out. Accept only genuinely passing task-specific metrics. On failure record `AI_MODEL_EXPERIMENTAL` or `NOT ACCEPTED` and stop after approved limits. No made-up >=90% claims.

## Stage H — Secure inference/evidence integration

Only actually accepted models get the `AI_MODEL_ACCEPTED` status. Preserve Keycloak, RLS, tenant isolation, LiveKit grants, recording consent, evidence controls and human review. Missing model must produce `NOT_ANALYZED`/`MODEL_NOT_CONFIGURED` and not simulated detection.

## Stage I — Final QA and documentation

At each step update `docs/sprints`, `docs/ai/models`, evidence and current `README.md` with truthful status; finish the comprehensive FYP-ready README and `docs/FINAL_PROJECT_IMPLEMENTATION_REFERENCE.md` at Sprint 25. Lack of institution approvals means demonstration may be complete while production readiness stays blocked.

## Separate approval required for

- Destructive Git operations, force pushes or overwriting remote history.
- Enabling remote GitHub Actions, remote writes unless explicitly separately approved.
- Major breaking changes or irreversible migrations on non-disposable data.
- Paid cloud/API services, OS/driver reconfiguration with high risk, unusual software licenses.
- Large downloads, high-cost resource-intensive training beyond agreed estimate/budget, unbounded automated retries.
- Collecting, transferring or persistently recording real student biometric/screen/audio data absent explicit approved basis.
- Pen-testing third-party services or deploying to real production/university environments.
- Automated academic disciplinary actions (never solely on model output).

For ordinary local implementation and reproducible tests after the baseline audit, progress autonomously and report verified results; do not repeatedly ask permission for tasks covered by this authorization. Stop for actual blockers or separately gated actions.

---

# PART 13 — SPRINT EXECUTION RULES

For each resumed sprint:

1. Read this prompt’s approved sprint requirements and compare historical repository specifications.
2. Identify dependencies and prior implementations.
3. Prepare an implementation plan.
4. Define acceptance criteria.
5. Implement the required functionality.
6. Write automated tests.
7. Run relevant regression tests.
8. Run relevant security checks.
9. Validate integration points.
10. Record failures and fixes.
11. Produce reproducible acceptance evidence.
12. Update the sprint status.
13. Update technical documentation.
14. Proceed only when dependencies and gates are satisfied.

Maintain the existing sprint evidence conventions.

Do not invent test counts or claim verification without actual execution.

Avoid enabling GitHub Actions, force-pushing or deploying to production without explicit approval.

Use a dedicated development branch unless instructed otherwise.

Do not commit credentials, personal records, biometric media, raw datasets or large model weights.

---

# PART 14 — REQUIRED DOCUMENTATION FOR EVERY SPRINT

**Documentation is mandatory and must be maintained throughout development, not reconstructed from memory at the end.**

Create or update an individual Markdown document for each verified sprint.

Suggested location:

`docs/sprints/SPRINT_01.md`

`docs/sprints/SPRINT_02.md`

Continue through:

`docs/sprints/SPRINT_25.md`

If the existing repository has a different established documentation convention, preserve it and provide equivalent information.

Each sprint document must contain:

### 1. Sprint Identification

- Sprint number
- Sprint title
- Sprint objective
- Status
- Dependencies
- Start/end dates where reliably recorded

### 2. Requirements

- Original specification
- Functional requirements
- Non-functional requirements
- Acceptance criteria

### 3. Features Implemented

Explain each implemented module in clear technical English.

Distinguish implemented features from planned features.

### 4. Architecture

Document:

- Relevant frontend components
- Backend services
- API endpoints
- Database tables
- Migrations
- Authentication/authorization interactions
- Relevant architecture decisions

### 5. Technologies and Packages

Document the actual technologies used:

- Programming languages
- Frameworks
- Libraries
- Package names
- Installed versions
- Why each major technology was selected
- How packages interact

Do not list technologies as used unless confirmed.

### 6. Implementation Details

Describe:

- Main source files
- Important classes/functions
- API contracts
- Data flow
- Security handling
- Error handling
- Relevant configuration

### 7. Testing and Verification

Include:

- Test categories
- Commands executed
- Actual pass/fail counts
- Integration checks
- Security checks
- Browser checks
- Known failures
- Evidence file paths

### 8. Challenges and Resolutions

Explain actual:

- Bugs
- Compatibility issues
- Integration failures
- Security problems
- Performance challenges
- Fixes and remaining limitations

### 9. Sprint Outcome

Clearly state:

- What was completed
- What was not completed
- Acceptance decision
- Remaining blockers
- Dependencies for the next sprint

### 10. Academic Report Notes

Include a short plain-English explanation suitable for a Final Year Project implementation chapter.

Do not present proposed work as completed.

---

# PART 15 — ADDITIONAL DOCUMENTATION FOR EVERY AI MODEL

For every AI model, create a model-specific technical report and model card.

Suggested location:

`docs/ai/models/<model_identifier>/`

Each AI model report must document:

## Model identity

- Model name
- Model architecture
- Model task
- Model version
- Starting pretrained weights, if any
- Model framework
- License
- Training status
- Acceptance status

## Dataset details

- Dataset names
- Official URLs
- Licenses
- Dataset versions
- Raw sample counts
- Cleaned sample counts
- Positive samples
- Negative samples
- Class distributions
- Image/video dimensions
- Annotation format
- Cleaning operations
- Removed/quarantined samples and reasons
- Split strategy
- Dataset manifest hashes

## Training details

- GPU model
- Dedicated VRAM
- CPU and RAM
- Python version
- CUDA/PyTorch versions
- Training commands
- Training duration
- Number of epochs
- Batch size
- Learning rate
- Optimizer
- Scheduler
- Input image resolution
- Data augmentation
- Mixed-precision settings
- Early stopping
- Checkpoint selection policy
- Random seed
- Hyperparameter experiments

## Evaluation details

- Validation sample counts
- Independent test sample counts
- Accuracy where meaningful
- Precision
- Recall
- F1
- Confusion matrix
- AP and mAP where applicable
- False-positive analysis
- False-negative analysis
- Small-object performance
- Webcam/video evaluation
- Detection latency
- Inference FPS
- GPU and memory use

## Model generalization

Explain:

- Overfitting checks
- Training/validation gaps
- Data leakage checks
- Cross-domain limitations
- Real webcam performance
- Failure cases
- Known deployment risks

## Final acceptance

Clearly document:

- ACCEPTED
- NOT ACCEPTED
- EXPERIMENTAL
- BLOCKED

Include the predefined acceptance criteria and actual result for each.

Never claim a model passed based on a fabricated or selectively chosen result.

## Model artifact management

Document:

- Model artifact name
- SHA-256 checksum
- Artifact storage location
- Export format
- Inference configuration
- Model version
- Deployment/rollback procedure

Do not embed trained weight binaries into documentation.

---

# PART 16 — FINAL README AND FYP REPORT REFERENCE

**THIS SECTION IS MANDATORY. DO NOT SKIP IT.**

At the end of the development program, generate a comprehensive, accurate, professional project README and a detailed implementation reference.

Update the project root:

`README.md`

Preserve relevant existing content and improve it rather than blindly replacing it.

Also create:

`docs/FINAL_PROJECT_IMPLEMENTATION_REFERENCE.md`

Maintain truthful work-in-progress versions while development is incomplete.

The completed README and implementation reference must support FYP final-report preparation.

## Required README structure

### 1. Project Title

NeuroProctor Enterprise

### 2. Project Overview

Explain:

- What NeuroProctor is
- The problem it addresses
- Its target users
- Its academic purpose
- Its security/privacy goals

### 3. Problem Statement

Describe the challenges of conducting monitored remote university examinations.

### 4. Project Objectives

Explain the main functional, security and AI objectives.

### 5. System Architecture

Describe the verified actual architecture.

Include diagrams where appropriate for:

- Frontend
- Backend
- Authentication
- Database
- LiveKit media
- AI inference
- Model registry
- Incident/evidence workflows

Generate Mermaid diagrams or equivalent text diagrams where practical.

### 6. Technology Stack

Document the actual technologies used, organized by category:

- Frontend
- Backend
- Databases
- Authentication
- Real-time media
- AI/ML
- Computer vision
- Model serving
- DevOps
- Testing
- Security
- Monitoring

For every major technology, explain its purpose.

### 7. Packages and Dependencies

Include:

- Actual important package names
- Installed or locked versions
- Why the packages were selected
- Relevant compatibility constraints
- References to dependency lockfiles

Do not invent package versions.

### 8. Complete Sprint 01–25 Documentation

**Each sprint must have its own separate subsection.**

For each sprint include:

- Sprint number
- Sprint title
- Objectives
- Features developed
- Technologies/packages involved
- Important implementation files
- Tests performed
- Verification outcome
- Status
- Remaining work
- Link to the individual sprint document

Document all 25 original sprints, even if some are incomplete.

Clearly distinguish implemented, accepted, blocked and planned functionality.

### 9. AI Development Sprints / Work Packages

Give each AI work package a separate subsection.

Include:

- Purpose
- Dataset engineering
- Model architecture
- Training process
- Optimization
- Evaluation
- Integration
- Acceptance result

### 10. Dataset Catalog

Create a detailed table covering every actual dataset used:

| Dataset | Task | Source | License | Sample Count | Classes | Processing | Split | Version |
|---|---|---|---|---|---|---|---|---|

Document webcam-video datasets separately where appropriate.

### 11. AI Models Catalog

Create a detailed table:

| Model | Task | Framework | Dataset Version | Training Setup | Accuracy | Precision | Recall | F1 | mAP | Status |
|---|---|---|---|---|---|---|---|---|---|---|

Use N/A for metrics that are not applicable.

Use NOT EVALUATED where no real evaluation exists.

### 12. Model Training Methodology

Explain:

- Preprocessing
- Annotation checking
- Train/validation/test splitting
- Data augmentation
- Model selection
- Hyperparameter tuning
- Overfitting prevention
- Early stopping
- Checkpointing
- Independent testing
- Acceptance gates

### 13. Webcam Video Testing

Explain the actual:

- Video datasets
- Test scenarios
- Frame processing
- Temporal confirmation
- Event-level metrics
- False-alert evaluation
- Latency and FPS measurements

### 14. Security and Privacy

Document the actual:

- Authentication
- Authorization
- Tenant isolation
- Database security
- Live media protection
- Audit logging
- Biometric data safeguards
- Evidence access controls
- Retention and deletion policies

Clearly distinguish implemented controls from required deployment approvals.

### 15. Installation and Setup

Provide verified commands and prerequisites for:

- Cloning repository
- Installing dependencies
- Environment configuration
- Starting development services
- Setting up the database
- Running migrations
- Starting frontend/backend
- Configuring LiveKit
- Configuring the AI environment, if implemented

Never include actual secret credentials.

### 16. Running AI Training

Include actual reproducible commands for:

- Dataset preparation
- Dataset validation
- Training
- Checkpoint resume
- Model evaluation
- Video testing
- Model export
- Inference benchmarking

Commands must match real source files.

### 17. Testing the Project

Include actual test commands for:

- Frontend tests
- Backend tests
- Database integration
- Browser tests
- Security tests
- API contracts
- AI evaluation
- End-to-end workflows

### 18. Results and Performance

Present actual measured performance, including:

- Test counts
- API verification
- Security checks
- Model metrics
- Inference performance
- Video evaluation
- Resource usage

Use tables and graphs where supported by evidence.

### 19. Challenges and Solutions

Explain significant implementation challenges and verified fixes.

### 20. Current Project Status

State the true completion state.

Do not label the project fully complete or production-ready while work remains.

### 21. Limitations

Describe:

- Model performance limits
- Hardware limits
- Data limitations
- Privacy restrictions
- Unsupported cases
- Operational constraints
- Remaining integration requirements

### 22. Future Improvements

Explain planned improvements separately from implemented features.

### 23. Project Folder Structure

Provide an accurate repository tree explaining important directories and files.

### 24. Reproducibility and Evidence Index

Link to:

- Sprint evidence
- AI training configurations
- Dataset manifests
- Model cards
- Evaluation reports
- Security verification records
- Architecture decisions

### 25. FYP Report Preparation Guide

Include a section mapping verified project documentation to likely university thesis chapters:

- Introduction
- Problem statement
- Literature/related work
- Requirements analysis
- System design
- Implementation
- AI methodology
- Testing and evaluation
- Results and discussion
- Limitations
- Conclusion and future work

Provide an index of useful diagrams, figures, tables and screenshots.

Do not invent academic references, test results or evidence.

---

# PART 17 — FINAL IMPLEMENTATION REFERENCE REQUIREMENTS

The file:

`docs/FINAL_PROJECT_IMPLEMENTATION_REFERENCE.md`

must be more detailed than the root README.

It should act as the authoritative implementation record for FYP report generation.

Include:

1. Executive project summary
2. Verified development chronology
3. All 25 sprint descriptions
4. All AI work-package descriptions
5. Technology decision records
6. Full package/dependency inventory references
7. Dataset catalog and licensing
8. Model selection rationale
9. Model architecture descriptions
10. Training methodology
11. Hyperparameter configurations
12. Model evaluation tables
13. Webcam-video evaluation
14. Backend/frontend integration
15. Security and privacy design
16. Database design summary
17. API/module descriptions
18. Testing methodology
19. Reproducibility commands
20. Screenshots and evidence index
21. Problems encountered and solutions
22. Actual final results
23. Known limitations
24. Deployment readiness status
25. Future work and research opportunities

Keep references tied to actual source files, evidence and experiment records.

Where information is unavailable, mark it UNKNOWN or NOT RECORDED rather than guessing.

---

# PART 18 — CONTINUOUS DOCUMENTATION POLICY

Do not wait until the final sprint to remember implementation details.

After every completed sprint:

- Update its sprint Markdown file.
- Update sprint status.
- Update architecture notes.
- Update important dependency information.
- Update test evidence references.
- Update the implementation reference.
- Update model documentation if AI work changed.
- Preserve an accurate changelog.

Do not rewrite previously accepted historical results without evidence.

At the final project completion stage, consolidate everything into the root README and final implementation reference.

---

# PART 19 — SECURITY AND SAFETY REQUIREMENTS

All development must preserve the project's security model.

Never:

- Bypass tenant isolation
- Bypass authentication
- Share private media across tenants
- Expose student recordings publicly
- Log biometric secrets or embeddings carelessly
- Record student media without authorization
- Commit secrets to Git
- Introduce persistent evidence collection without the relevant privacy requirements
- Automatically declare cheating based on one AI prediction
- Fabricate tests or metrics
- Claim production readiness without required approvals

Keep AI monitoring outputs explainable and reviewable where feasible.

Record uncertainty, confidence and relevant context.

Real deployment requires appropriate university permissions, privacy review, security validation and operational acceptance.

---

# PART 20 — EXACT FIRST TASK AND REQUIRED REPORT

**FIRST ACTION: PROTECT THE USER'S WORK AND RUN THE MANDATORY FULL HEALTH/DEPENDENCY AUDIT.** Do not start Sprint 08, download new AI data, install major packages, or train before this baseline audit. Your initial inspection should be read-only and use existing repo/runtime tools. After documenting findings you have already been granted authorization for ordinary local work as defined in Part 12.

## Step 1 — Repository discovery and preservation

Find the actual `FYP` checkout, `git status --short`, HEAD, branch, remotes and unpushed Sprint 08 work; compare commit `a36937a` if available. Never wipe uncommitted work.

## Step 2 — Inspect and verify Sprints 01–07

Read the reported implementation and evidence; independently inspect and test each Sprint 01–07 against source and the Part 2 requirements. The existing suite's historical pass counts are not current claims. Run actual non-destructive unit/integration/security/build/browser checks as the environment supports. Record pass, fail, skip and blocked separately. Do **not** change anything already correct.

## Step 3 — Complete environment and software inventory

Enumerate installed and missing frontend/backend/DB/Keycloak/LiveKit/Docker/testing/security/AI/GPU tools and all lockfile/package-version requirements. Detect incompatible or uninstalled packages, browser binaries, external credentials and required future services. Identify exact trusted installation steps, estimated sizes, purpose and whether download is necessary now or only later. No unnecessary downloads/upgrades.

## Step 4 — Reconcile the full approved roadmap

Use this consolidated Part 4 as authoritative for Sprints 09–25, and Parts 2–3 for earlier sprint scope. Compare it with actual repository docs and implementation. Identify contradictions as historical gaps, not missing requirements. Produce all 25 status rows plus AI work package/dependency mapping.

## Step 5 — Sprint 08 recovery

Inspect existing Sprint 08 files, pending full regression/security and manual browser permission tests. Determine what is left and whether a user action is needed. If native-browser human interaction is required, provide clear instructions and mark that subgate awaiting evidence rather than reporting pass.

## Step 6 — GPU and AI feasibility

Verify the reported Windows laptop with 32 GB RAM, **4 GB dedicated NVIDIA GTX 1650 Ti VRAM**, separate ~60 GB and ~120 GB free SSD partitions. Check actual free space, `nvidia-smi`, Python/CUDA/PyTorch feasibility and dataset/training budgets. No old Kaggle dataset/checkpoint availability. Avoid early heavy downloads/training.

## Step 7 — Generate audit documentation and respond with evidence

Produce the Part 3A health/dependency reports and original 25 sprint reconciliation matrix; include actual test commands/results and specific paths. Prioritize proven issues by criticality and say explicitly whether any completed sprint actually needs a code change.

**Your first progress report MUST include:**

1. Workspace/Git/branch/uncommitted preservation findings.
2. Per-sprint 01–07 verification matrix with real evidence and exact tests.
3. Broken/changed functionalities, if any, with smallest necessary repairs.
4. Full dependency/software/package list, missing downloads and installation plan.
5. GPU/memory/SSD feasibility (4 GB dedicated VRAM budget).
6. Original 01–25 implementation reconciliation against Part 4.
7. Sprint 08 actual remaining acceptance tests.
8. AI new-dataset training plan and privacy/license blockers.
9. Exact next implementation scope and permitted actions.
10. Files written for audit/docs, and any unavailable human/external checks.

**Then, without asking again for routine permission, resume the earliest incomplete sprint once the health-audit gate has been reported and blockers addressed, under Part 12's existing authorization.** Request separate user approval only for listed high-impact actions. Continue to record accurate sprint results and documentation; never claim final production readiness without institutional authorization.

---

# FINAL NON-NEGOTIABLE INSTRUCTIONS

- THIS file is the only controlling Codex project prompt; previous master prompts are superseded.
- FIRST re-verify every accepted Sprint 01–07, the development environment, integrations, security and test evidence.
- Determine exactly which packages/tools/services must be downloaded, installed, upgraded or configured; justify every item.
- Do not modify a passing sprint or update dependencies unnecessarily.
- Use the approved requirements for all Sprints 01–25 and reconcile actual implementation status honestly.
- Preserve Sprint 08 local changes and resume its unverified work after the completed-sprints health audit.
- Work only on the earliest incomplete prerequisite and avoid unrelated refactors.
- Use **32 GB RAM / 4 GB dedicated VRAM** as the reported verified baseline, with remaining disk checked before training.
- Train entirely new dataset/ML pipelines; no old Kaggle files or checkpoints are available.
- Use clean correctly annotated diverse real-world data and independently annotated webcam-style videos; keep difficult negatives.
- Target >=90% accuracy/precision/recall/F1 where meaningful, plus domain metrics, but never promise or fabricate them.
- Strict split isolation; no holdout leakage, train-only augmentation, bounded early stopping and hyperparameter tuning.
- Preserve tenant isolation, Keycloak, PostgreSQL RLS, WebRTC/LiveKit and human review of allegations.
- Use non-destructive local implementation authorization as specified; seek additional approval only for high-impact actions.
- At every sprint, record code, exact packages/versions, dataset license, model/training params, genuine test outputs, failures and evidence.
- Maintain per-sprint Markdown files, model cards, root README and the FYP final implementation reference with accurate current status.
- Never claim the project has finished all 25 sprints or is production-ready before all relevant verification, approvals and gates pass.

**BEGIN NOW: READ-ONLY REPOSITORY INSPECTION, SPRINTS 01–07 VERIFICATION, AND SOFTWARE/DEPENDENCY AUDIT. FIRST REPORT THE EVIDENCE; THEN PROCEED WITH AUTHORIZED LOCAL IMPLEMENTATION FROM THE TRUE INCOMPLETE SPRINT.**
