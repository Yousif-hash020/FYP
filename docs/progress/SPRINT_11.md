# Sprint 11 ? — AI Serving, Model Registry and Fresh Local Training Infrastructure

## Identification

Status: NOT STARTED; planning record only. Start/end: NOT RECORDED. Depends on accepted prior software prerequisites. AI acceptance is a separate track. Authority: [consolidated handover](../specifications/NEUROPROCTOR_AUTHORITATIVE_HANDOVER.md), Part4.

## Original requirements and acceptance

**Objective:** Implement secure AI inference contracts and the foundation for a new, reproducible local training program.

**Implement:** Isolated AI inference adapters/gateway with authenticated service principals, tenant/attempt-scoped work, typed schemas/versions, frame PTS and request IDs, bounded queues, backpressure, timeouts, rate/size limits, health observability, CPU/GPU selection and safe disabled/unconfigured states. Registry records models, tasks, artifact hashes, dataset provenance, licenses, evaluation gates and promotion/rollback; secure quarantined bundle import, safe loader formats (no arbitrary untrusted pickle execution), import validation and staged approval. Implement `MODEL_NOT_CONFIGURED` and `NOT_ANALYZED` instead of fake results.

**Training workstream starts here:** Verify actual 4 GB GPU, drivers/PyTorch/environment, disk, config/train/eval scripts, checkpoint resume, experiment tracking, dataset acquisition/cleaning and video test harness. All old Kaggle artifacts unavailable. Build **new** dataset and training pipeline; allowed licensed pretrained weights as starting points. Do not represent serving-platform contract acceptance as model acceptance.

**Acceptance gate:** Security/tenant negative tests, schema/PTS validation, corrupt model rejection, absent model behavior, production TEST_MODE refusal, rollback, bounded resource usage, model registry status, API contracts and reproducible local ML smoke. Mark `AI_CONTRACT_ONLY` when no accepted models are present; separately `AI_MODEL_ACCEPTED` only after real independent evaluation.

## Features and architecture

No implementation accepted for this scope in this checkout. Preserve the existing UI, modular API, forced tenant RLS, server session/CSRF and private SFU boundaries. Source/endpoints/tables/migrations for this stage: NOT IMPLEMENTED. Prior source is in [reconciliation](SPRINT_RECONCILIATION_MATRIX.md).

## Technologies and implementation details

No sprint-specific package installed or version chosen. Future components and version/access questions: [dependency inventory](DEPENDENCY_AND_SOFTWARE_REQUIREMENTS.md). Pin and justify actual selections when implemented. No model/data acquisition or metric is recorded.

## Tests, challenges and outcome

Sprint-specific tests: NONE. Acceptance: NOT ACCEPTED. Current prerequisite verification is recorded separately in [health audit](COMPLETED_SPRINTS_HEALTH_AUDIT.md). Dependency, native human or institution checks cannot be passed by mocks. This planning record does not complete a sprint.

## Academic notes

Use this approved scope for requirements/design; implementation/results must cite future actual code, exact versions and real test/evaluation evidence. No start/end dates or results are invented.
