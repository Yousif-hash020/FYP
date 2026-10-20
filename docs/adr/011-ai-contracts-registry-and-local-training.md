# ADR 011: AI contracts, model registry and local training

Status: implementation started on 2026-10-20. The private contract/quarantine core is verified on b3a1b65; registry persistence and training remain pending. Authority: consolidated handover, Sprint 11 and Part 12. Software acceptance and model acceptance are separate.

## Service boundary

The transactional API owns registry metadata, authorization and audit. A separate AI app owns inference scheduling and eventual model execution. Public inputs cannot select filesystem paths, arbitrary URLs, Python imports, devices or service privileges. Required owning ports must recheck current tenant/attempt/policy/source and segment bindings, and resolve only accepted task/model revisions. No accepted model returns MODEL_NOT_CONFIGURED and NOT_ANALYZED without fetching frames. An accepted catalog entry alone cannot imply an installed runtime or generate observations.

| Component | Responsibility and current state |
| --- | --- |
| Private contract gateway | Implemented: authenticated service principals, tenant allowlists, strict v1 metadata schemas, request/nonce replay rejection, PTS/source validation and bounded admission |
| Owning scope/catalog ports | Protocols implemented; real policy/segment and PostgreSQL adapters pending |
| Quarantine import | Implemented: bounded stream copy, exact SHA-256/size verification, generated paths and explicit QUARANTINED receipt; no model loader or format-validity claim |
| Core registry/governance | Pending: forced tenant RLS, immutable provenance/evaluation references, audited transitions, promotion and rollback |
| Model execution adapters | Pending: validated artifacts, CPU/GPU selection, subprocess resource limits, bounded actual inference and runtime observability |
| Training commands | Pending: versioned configs, dataset/split validation, actual train/evaluate, checkpoint resume and experiment/video evaluation artifacts |

The gateway defaults to two concurrent and four waiting requests, a two-second processing timeout, 32 KiB request bodies, 32 frames per request and 60 requests per service-principal/tenant minute. Configured limits are bounded. Requests have a maximum ten-second deadline and retain exact segment/PTS/timebase/digest bindings. Replay/rate/queue state is process-local; no distributed or production acceptance is implied. TEST_MODE is allowed only in the explicit test environment and never bypasses authentication. The app factory is not mounted on the ordinary API or deployed.

## Artifact and model governance

Bundles begin QUARANTINED. The implemented import accepts only ONNX/safetensors manifest formats but does not parse or load those formats. A matching hash proves only that copied bytes match the submitted manifest; its receipt explicitly says format validation NOT_PERFORMED. Future validation must check format, bounded tensor shapes/offsets, task labels, provenance, license rights and runtime compatibility before a validated state. No arbitrary pickle or executable Python model import is allowed. Never infer AI_MODEL_ACCEPTED from a submitted metric, file extension or artifact hash. Promotion requires independent task-specific held-out evaluations and governance approval; rollback selects a previously accepted immutable revision without rewriting history.

## Training and acquisition

Use new, authorized, licensed data and source/session/subject-disjoint splits. Record source/dataset/config hashes, rights evidence, label audit, duplicate controls and independent video evaluation. Keep final test data out of tuning. Preserve checkpoints and enforce resume compatibility. Synthetic fixtures establish software behavior only; actual task metrics require independent real runs. No old Kaggle artifact is assumed available.

The October 20 audit found GTX 1650 Ti with 4096 MiB VRAM, driver 617.42, 31.84 GiB RAM and eight logical processors. PyTorch and NumPy are absent from the API environment. Keep ML packages isolated from the ordinary API. Prepare a bounded 4 GiB VRAM profile and CPU smoke mode, then verify an official compatible framework build. Hardware presence does not establish CUDA/framework or training readiness.

Ordinary local contract/registry/training-command code proceeds under existing authorization. Before a separately gated large ML acquisition or costly run, prepare exact package/model/dataset sources, licenses, hashes, download/disk estimates, run limits and success criteria under Part 12. The earlier Docker-stack approval does not authorize ML data/framework acquisition or costly GPU training. No dataset, weights, ML framework installation, training or model quality result has occurred.

## Focused evidence

Twenty contract/quarantine cases pass, with an additional strengthened typed-OpenAPI case. Ruff, Mypy and deterministic schema checks pass; scoped Bandit reports zero findings/errors. See [Sprint 11 evidence](../progress/evidence/SPRINT_11.json). These checks use real ASGI handling and temporary filesystem imports with fixture scope/catalog ports. PostgreSQL registry isolation, governance/rollback, genuine ML smoke and independent model acceptance remain unverified. The current service status is AI_CONTRACT_ONLY.
