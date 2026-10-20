# Sprint 11 - AI Serving, Model Registry and Fresh Local Training Infrastructure

## Identification

Status: IN PROGRESS. Started 2026-10-20 after focused Sprint 10 acceptance. End: NOT RECORDED. The contract and quarantine core is verified; full Sprint 11 acceptance remains false. AI acceptance is a separate track. Authority: [consolidated handover](../specifications/NEUROPROCTOR_AUTHORITATIVE_HANDOVER.md), Part4.

## Original requirements and acceptance

**Objective:** Implement secure AI inference contracts and the foundation for a new, reproducible local training program.

**Implement:** Isolated AI inference adapters/gateway with authenticated service principals, tenant/attempt-scoped work, typed schemas/versions, frame PTS and request IDs, bounded queues, backpressure, timeouts, rate/size limits, health observability, CPU/GPU selection and safe disabled/unconfigured states. Registry records models, tasks, artifact hashes, dataset provenance, licenses, evaluation gates and promotion/rollback; secure quarantined bundle import, safe loader formats (no arbitrary untrusted pickle execution), import validation and staged approval. Implement `MODEL_NOT_CONFIGURED` and `NOT_ANALYZED` instead of fake results.

**Training workstream starts here:** Verify actual 4 GB GPU, drivers/PyTorch/environment, disk, config/train/eval scripts, checkpoint resume, experiment tracking, dataset acquisition/cleaning and video test harness. All old Kaggle artifacts unavailable. Build **new** dataset and training pipeline; allowed licensed pretrained weights as starting points. Do not represent serving-platform contract acceptance as model acceptance.

**Acceptance gate:** Security/tenant negative tests, schema/PTS validation, corrupt model rejection, absent model behavior, production TEST_MODE refusal, rollback, bounded resource usage, model registry status, API contracts and reproducible local ML smoke. Mark `AI_CONTRACT_ONLY` when no accepted models are present; separately `AI_MODEL_ACCEPTED` only after real independent evaluation.

## Features and architecture

The new analysis module implements strict metadata-only v1 contracts, a separate private FastAPI gateway, HMAC service principals, configured tenant allowlists and required owning scope/catalog ports. It is not mounted on the ordinary API. Requests carry exact scope, source, revision, PTS/timebase, digests and deadlines. The gateway bounds request size, request replay, rate, concurrent/waiting work and processing time. Missing models return NOT_ANALYZED/MODEL_NOT_CONFIGURED without fetching media; an accepted catalog revision without a runtime returns MODEL_RUNTIME_UNAVAILABLE. TEST_MODE cannot bypass authentication and is refused outside the explicit test environment.

Quarantine import copies a bounded operator-supplied stream to internally generated UUID paths, checks exact size and SHA-256 and writes an explicit QUARANTINED receipt. It never imports Python, extracts archives or loads tensor/model code. Format validation remains NOT_PERFORMED. No PostgreSQL registry table or migration, governance endpoint, promotion/rollback or real model adapter is implemented yet. The existing modular API and media path remain separate. See [ADR 011](../adr/011-ai-contracts-registry-and-local-training.md) and [reconciliation](SPRINT_RECONCILIATION_MATRIX.md).

## Technologies and implementation details

This slice uses existing Python 3.12.14, Pydantic/FastAPI and standard-library packages. No new dependency was installed. The independent generated contract is packages/contracts/analysis.v1.schema.json; scripts/generate_analysis_contracts.py --check detects drift. The private gateway OpenAPI includes the typed raw-authenticated request body. Replay/rate/queue state is process-local; it is not a distributed production implementation. The local host reports GTX 1650 Ti/4096 MiB VRAM, driver 617.42, 31.84 GiB RAM and eight logical processors; PyTorch/NumPy are absent from the API environment. This does not establish CUDA/framework or training readiness. See [dependency inventory](DEPENDENCY_AND_SOFTWARE_REQUIREMENTS.md).

## Tests, challenges and outcome

On source b3a1b65, 20 focused contract/quarantine cases pass in 1.16 seconds, with zero failures/errors/skips. A separate strengthened typed-OpenAPI case passes in 0.79 seconds. The cases exercise real ASGI request handling and temporary filesystem imports with fixture scope/catalog ports: unsigned/tampered/stale/replayed/foreign-tenant denials, current scope denial, PTS/source/schema/size/deadline boundaries, exact model revision binding, backpressure/timeouts/capacity recovery, TEST_MODE refusal, corrupt/truncated/oversized import rejection and honest missing-runtime outcomes. Ruff/Mypy/schema drift checks pass; scoped Bandit reports zero findings/errors. These are software tests, not live PostgreSQL registry isolation, real inference or ML evaluations. [Evidence](evidence/SPRINT_11.json) records the source, scope and hashed archive.

Next implementation: forced-RLS registry and audit/governance/rollback, owning scope/catalog adapters, training configuration/checkpoint/resume/experiment/video-evaluation commands, then a real ML smoke when the required environment and licensed data are authorized and installed. No full Sprint 11 or model acceptance is claimed.

## Academic notes

Cite the actual source revision and focused evidence for this initial software slice. Contract verification cannot establish AI_MODEL_ACCEPTED, model accuracy or production capacity. Training, dataset acquisition and independent quality evaluation have not occurred.
