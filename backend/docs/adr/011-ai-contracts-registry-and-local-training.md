# ADR 011: AI contracts, model registry and local training

Status: focused software foundations verified on 98b0147, 2026-10-20. PostgreSQL registry/governance, safe structural validation and training metadata are implemented. Actual ML execution and full Sprint 11/model acceptance remain pending; Sprint 12 contract work proceeds under the later focused-progress instruction. Authority: consolidated handover, Sprint 11 and Part 12. Software acceptance and model acceptance are separate.

## Service boundary

The transactional API owns registry metadata, authorization and audit. A separate AI app owns inference scheduling and eventual model execution. Public inputs cannot select filesystem paths, arbitrary URLs, Python imports, devices or service privileges. Required owning ports must recheck current tenant/attempt/policy/source and segment bindings, and resolve only accepted task/model revisions. No accepted model returns MODEL_NOT_CONFIGURED and NOT_ANALYZED without fetching frames. An accepted catalog entry alone cannot imply an installed runtime or generate observations.

| Component | Responsibility and current state |
| --- | --- |
| Private contract gateway | Implemented: authenticated service principals, tenant allowlists, strict v1 metadata schemas, request/nonce replay rejection, PTS/source validation and bounded admission |
| Owning scope/catalog ports | Private PostgreSQL accepted catalog implemented with signed proof/current revocation checks; approved processing policy and trusted frame extraction remain pending |
| Quarantine import | Implemented: bounded operator CLI, exact copy/hash bindings and safe safetensors structural validation; ONNX unavailable, no model loading or quality claim |
| Core registry/governance | Implemented: six forced-RLS tables, immutable provenance/policies/signed reports/history, independent approval, audit, versioned promotion/rollback and revocation |
| Model execution adapters | Pending: validated artifacts, CPU/GPU selection, subprocess resource limits, bounded actual inference and runtime observability |
| Training commands | Config/dataset/split/hash/byte checks, checkpoint compatibility and experiment metadata implemented; actual framework/train/evaluate/resume/video execution remains pending |

The gateway defaults to two concurrent and four waiting requests, a two-second processing timeout, 32 KiB request bodies, 32 frames per request and 60 requests per service-principal/tenant minute. Configured limits are bounded. Requests have a maximum ten-second deadline and retain exact segment/PTS/timebase/digest bindings. Replay/rate/queue state is process-local; no distributed or production acceptance is implied. TEST_MODE is allowed only in the explicit test environment and never bypasses authentication. The app factory is not mounted on the ordinary API or deployed.

## Artifact and model governance

Bundles begin QUARANTINED. The initial copy receipt remains QUARANTINED with format validation NOT_PERFORMED. A separate non-executing validator checks saved manifest/artifact bindings, duplicate-free JSON, supported safetensors dtypes, bounded shapes and exact data offsets/payload coverage. ONNX remains UNAVAILABLE. Structural validity cannot establish model/runtime compatibility, task labels, license rights or quality. Promotion requires signed operator validation and independent evaluation against an immutable policy declared before the run, followed by an administrator distinct from the registrar/report uploader. Signatures use canonical JSON so PostgreSQL JSONB key reordering preserves verification. The operator attestation key is separate and unconfigured by default. The registry and catalog recheck tenant/task/artifact/config/manifest/data/rights/gate bindings; no web client can submit an unsigned PASS flag to approve a model. No arbitrary pickle or executable Python model import is allowed. Never infer AI_MODEL_ACCEPTED from a submitted metric, file extension or artifact hash. Promotion requires independent task-specific held-out evaluations and governance approval; rollback selects a previously accepted immutable revision without rewriting history.

## Training and acquisition

Use new, authorized, licensed data and source/session/subject-disjoint splits. Record source/dataset/config hashes, rights evidence, label audit, duplicate controls and independent video evaluation. Keep final test data out of tuning. Preserve checkpoints and enforce resume compatibility. Synthetic fixtures establish software behavior only; actual task metrics require independent real runs. No old Kaggle artifact is assumed available.

The October 20 audit found GTX 1650 Ti with 4096 MiB VRAM, driver 617.42, 31.84 GiB RAM and eight logical processors. PyTorch and NumPy are absent from the API environment. Keep ML packages isolated from the ordinary API. Prepare a bounded 4 GiB VRAM profile and CPU smoke mode, then verify an official compatible framework build. Hardware presence does not establish CUDA/framework or training readiness.

Ordinary local contract/registry/training-command code proceeds under existing authorization. Before a separately gated large ML acquisition or costly run, prepare exact package/model/dataset sources, licenses, hashes, download/disk estimates, run limits and success criteria under Part 12. The earlier Docker-stack approval does not authorize ML data/framework acquisition or costly GPU training. No dataset, weights, ML framework installation, training or model quality result has occurred.

## Focused evidence

Eighty-nine of ninety focused foundation cases pass; the host cannot create the one skipped symlink fixture. A separate operator-import case and two actual PostgreSQL/API governance flows pass. Migrations 0001?0011 pass upgrade/downgrade/upgrade. Ruff, Mypy, generated contracts, TypeScript, scoped Bandit and secret checks pass. [Sprint 11 evidence](../progress/evidence/SPRINT_11.json) records runtime source 98b0147 and the final same-task foreign-tenant test refinement. Signed evaluation values in disposable tests are software fixtures, not real ML results. Actual preflight exits 2 with absent Torch/NumPy, training smoke NOT_RUN and training adapter NOT_IMPLEMENTED. No accepted real model, deployed inference or real participant data exists. The software foundation is accepted for focused continuation; the ML workstream and full Sprint 11 acceptance remain open.
