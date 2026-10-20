# Sprint 11 - AI Serving, Model Registry and Fresh Local Training Infrastructure

## Identification

Status: FOCUSED SOFTWARE FOUNDATIONS VERIFIED / AI_CONTRACT_ONLY. Started 2026-10-20; contract checkpoint on source 98b0147. Focused software-foundation acceptance is true; full Sprint 11 and real model acceptance remain false. The later user instruction authorizes progression after main-component checks, so Sprint 12 software work proceeds while the training/model track stays open. No full-regression claim.

## Original requirements and acceptance

**Objective:** Implement secure AI inference contracts and the foundation for a new, reproducible local training program.

**Implement:** Isolated AI inference adapters/gateway with authenticated service principals, tenant/attempt-scoped work, typed schemas/versions, frame PTS and request IDs, bounded queues, backpressure, timeouts, rate/size limits, health observability, CPU/GPU selection and safe disabled/unconfigured states. Registry records models, tasks, artifact hashes, dataset provenance, licenses, evaluation gates and promotion/rollback; secure quarantined bundle import, safe loader formats (no arbitrary untrusted pickle execution), import validation and staged approval. Implement `MODEL_NOT_CONFIGURED` and `NOT_ANALYZED` instead of fake results.

**Training workstream starts here:** Verify actual 4 GB GPU, drivers/PyTorch/environment, disk, config/train/eval scripts, checkpoint resume, experiment tracking, dataset acquisition/cleaning and video test harness. All old Kaggle artifacts unavailable. Build **new** dataset and training pipeline; allowed licensed pretrained weights as starting points. Do not represent serving-platform contract acceptance as model acceptance.

**Acceptance gate:** Security/tenant negative tests, schema/PTS validation, corrupt model rejection, absent model behavior, production TEST_MODE refusal, rollback, bounded resource usage, model registry status, API contracts and reproducible local ML smoke. Mark `AI_CONTRACT_ONLY` when no accepted models are present; separately `AI_MODEL_ACCEPTED` only after real independent evaluation.

## Implemented software

The isolated private gateway and strict v1 contracts retain authenticated service principals, tenant allowlists, PTS/source/timebase validation and bounded size/rate/replay/queue/deadline handling. Missing models return NOT_ANALYZED/MODEL_NOT_CONFIGURED, and a registry entry without an installed runtime cannot produce findings. The gateway is not mounted on the transactional API and has no permissive processing authority.

The registry now has six forced-RLS PostgreSQL tables, immutable manifests/policies/signed reports/decisions/deployment history and a monotonic active task binding. Only institution-scoped university administrators have model-governance access; normal session/Origin/CSRF and current privilege checks apply. Scoped reads and successful governance transitions are audited through the owning authorization port. Composite tenant foreign keys and restricted runtime grants preserve isolation.

Separate operator attestations bind exact tenant, model, artifact, manifest, config, quarantine and evaluation evidence. Approval requires actual structural validation and a signed independent evaluation against a predeclared task policy, then a different university administrator. Promotion/rollback checks current acceptance and expected binding revision; revoked models stop resolving. The private catalog rechecks signed evidence and gates. The default attestation key is unconfigured, and no actual model is accepted or executed.

The operator import CLI performs bounded local copy/hash validation and non-executing safetensors structural checks. ONNX is explicitly unavailable. Training foundations provide strict versioned configs, provenance, source/session/subject-disjoint train/validation/test manifests, duplicate rejection, bounded local byte checks, stable hashes, checkpoint/resume compatibility and experiment metadata. The actual preflight separates physical GPU inventory from absent PyTorch/runtime readiness. See [runbook](../runbooks/model-registry-and-training.md) and [ADR 011](../adr/011-ai-contracts-registry-and-local-training.md).

## Focused verification

On runtime source 98b0147, 89 of 90 focused foundation cases pass in 3.199 seconds; one actual Windows symlink case is skipped because the host account lacks creation privilege. A separate operator-import case passes in 0.283 seconds. Two actual PostgreSQL/API flows pass in 3.953 seconds, including migrations 0001?0011 upgrade/downgrade/upgrade, tenant/role/CSRF denials, trusted reports, independent approval, promotion/rollback, immediate revocation, forced RLS, same-task cross-tenant FK denial, immutable history and binding revision enforcement. Only the newly created synthetic database is removed.

The initial PG check exposed a real signature defect: JSONB reorders object keys. Canonical report signing fixes the round trip; failed diagnostics remain archived. A fixture argument error and a test transaction-boundary error are also retained, not counted as acceptance. Ruff/Mypy, generated API/private schemas, TypeScript and scoped secret checks pass. Scoped Bandit reports zero findings/errors over 1782 LOC. The final PG test tightens a same-task foreign-tenant assertion after the runtime checkpoint; the tested registry runtime is unchanged. [Evidence](evidence/SPRINT_11.json) records exact scope and hashed archives.

## Open training and model workstream

Actual preflight reports GTX 1650 Ti with 4096 MiB VRAM, driver 617.42 and eight logical CPUs. PyTorch/NumPy are absent; exit 2 truthfully reports BLOCKED_FRAMEWORK_ABSENT, training smoke NOT_RUN and training adapter NOT_IMPLEMENTED. Actual train/evaluate/resume execution, independent video testing, framework compatibility and licensed dataset/label audit remain pending. No ML framework, weights or dataset was downloaded and no training occurred. Large acquisitions/costly runs still require their Part 12 budget and approval.

The current exam policy has no explicit approved AI-processing basis/notice, and evidence hashes authenticate whole recording segments rather than extracted frames. Those owning policy and frame-attestation boundaries must be implemented before any real attempt analysis. No recording permission is repurposed as biometric authorization. Software fixtures prove neither model quality nor real identity correctness. Full Sprint 11 acceptance stays open while focused contract progress continues to Sprint 12.
