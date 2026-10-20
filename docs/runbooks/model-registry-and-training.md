# Private model registry and local training foundations

Current source: 98b0147. This is a verified local software foundation, with no accepted real model, configured inference runtime, ML framework installation, dataset acquisition or training run. The API stores metadata; model files stay in an operator-owned quarantine directory. Model processing is not enabled by recording permission.

## Registry and governance

The cookie-authorized `/api/v1/models` endpoints require an active institution-scoped university administrator. Exam administrators, students, invigilators and incident reviewers receive no model-governance privilege from those roles. Mutations require the normal allowed Origin, HttpOnly session and CSRF token. Every successful governance transition and metadata read is audited in the authorization transaction.

| Route | Purpose |
| --- | --- |
| `POST /api/v1/models` | Register an immutable manifest and opaque quarantine ID; initial state is QUARANTINED |
| `GET /api/v1/models/{id}` | Read the current tenant's model metadata |
| `POST /api/v1/models/evaluation-policies` | Declare immutable task metrics, thresholds, sample minimum and approval/rights references before evaluation |
| `POST /api/v1/models/reports` | Ingest a signed structural-validation or independent-evaluation attestation; returns the report UUID |
| `POST /api/v1/models/{id}/approve` | Require both bound reports, passing task policy and a different university administrator |
| `POST /api/v1/models/{id}/revoke` | Append revocation against the expected prior decision |
| `GET /api/v1/models/tasks/{task}/active` | Read the versioned task binding; revoked models are unavailable |
| `POST /api/v1/models/tasks/{task}/promote` | Select a currently approved revision using the expected binding revision |
| `POST /api/v1/models/tasks/{task}/rollback` | Select a previously active, still-approved revision of the same tenant/task |

Migration 0011 creates six forced-RLS tables: immutable models, evaluation policies, signed reports, governance decisions and deployment history, plus a versioned active binding. Tenant/actor/model/report foreign keys prevent mixed scopes. The limited runtime role receives SELECT/INSERT and only the binding's model/revision UPDATE columns. Immutable triggers retain history. Decisions and task bindings use monotonic revisions; writes serialize with privilege changes through the existing tenant lock.

`NEUROPROCTOR_MODEL_ATTESTATION_KEY` is an optional, separate operator HMAC key of at least 32 bytes. It is absent by default, so signed-report ingestion cannot be used until an operator configures it. Keep it in protected environment/secret configuration, separate from browser sessions and other service keys. The import CLI reads this key only from its process environment; it does not load the API .env file. There is no public signing endpoint. Signatures use a canonical JSON representation because PostgreSQL JSONB reorders object keys. The registry validates task/model/tenant/config/artifact/manifest bindings and attestation freshness; the catalog also rechecks signed evidence, policy and current revocation before selecting a model. Key rotation and distributed deployment procedures are not accepted by this local check.

An evaluation policy must predate its evaluation run. Required task metrics have no invented default thresholds: the institution supplies its predeclared policy and documented approval basis. Held-out data must differ from the training manifest, with independent split/rights/evaluation artifact references. Final approval requires an administrator different from the registrar and report uploader. The actual evaluation producer, model/runtime compatibility and independent quality program remain to be implemented and exercised. Synthetic fixture reports in disposable tests do not establish real model quality or model acceptance.

## Safe local artifact import

Provision an operator-owned quarantine root with appropriate host ACLs before import. The current importer and validator require a private root without concurrent modification. Windows file modes alone are not an ACL provisioning mechanism.

```powershell
apps/api/.venv/Scripts/python.exe scripts/import_model_bundle.py --manifest artifacts/operator/model-manifest.json --weights artifacts/operator/weights.safetensors --quarantine-root artifacts/private-model-quarantine --institution YOUR_INSTITUTION_UUID
```

The tool reads only the explicitly selected local files and copies at most the manifest's declared 256 MiB artifact limit. It verifies size/SHA-256, uses generated UUID paths and checks saved receipt bindings. Safetensors validation checks bounded duplicate-free JSON, supported byte-aligned dtypes, shapes, exact tensor offsets and full payload coverage. It rejects unsafe paths, hard links, symlink/reparse traversal and changed files. It never loads a framework, imports model code, executes pickle, extracts archives or downloads a URL. An unavailable ONNX parser produces UNAVAILABLE, with no structural attestation.

Successful output remains QUARANTINED / NOT_EVALUATED and contains a metadata registration command, structural receipt and, only when the separate key is configured, a signed validation attestation. Exit 0 means the validation attestation was produced; exit 2 means the bundle remains unaccepted with an unavailable parser or missing signer; exit 1 means import rejection. Copying/hash validation alone cannot confer model acceptance. No raw biometric data is used by the software tests.

The Windows host could not create the test symlink, so that single live symlink test is skipped and retained as unverified. Other structural negatives, including an actual hard-link rejection, pass. Do not represent the skip as a successful host security check.

## Training preparation

```powershell
apps/api/.venv/Scripts/python.exe scripts/ml_preflight.py
apps/api/.venv/Scripts/python.exe scripts/ml_preflight.py --config artifacts/operator/train.json --dataset artifacts/operator/dataset.json --data-root artifacts/operator/data
```

The preflight is read-only and performs no framework import, package/model/data acquisition or training. It reports physical GPU inventory separately from framework/runtime readiness. It validates bounded versioned configuration, dataset provenance, exact-content duplicates and source/session/subject-disjoint train/validation/test groups. Optional byte checking verifies only bounded local files against their manifests, not label correctness, rights, authenticity or perceptual near-duplicates. Metadata hashes are canonical and stable. Checkpoint compatibility preserves exact config/dataset/framework bindings and the original run budget; it does not load or resume a model. Experiment records carry NOT_EVALUATED model status.

Current hardware: GTX 1650 Ti, 4096 MiB VRAM, driver 617.42 and eight logical CPUs. PyTorch and NumPy are absent from the API environment. The observed preflight exit is deliberately 2, with BLOCKED_FRAMEWORK_ABSENT, training smoke NOT_RUN and training adapter NOT_IMPLEMENTED. Actual train/evaluate/resume execution, independent video evaluation and compatible CPU/GPU framework probing remain pending. No ML smoke or accuracy is claimed from metadata tests.

Under [Part 12 of the controlling handover](../specifications/NEUROPROCTOR_AUTHORITATIVE_HANDOVER.md), ordinary code work is authorized. A large framework/model/dataset acquisition or costly GPU run needs the separately scoped source/license/disk/VRAM/duration/stop-condition budget and approval. The earlier Docker-stack download approval is not an ML acquisition budget. No such acquisition has occurred.

## Focused verification and boundaries

Real PostgreSQL tests exercise authorized registration, trust/evaluation gates, independent approval, promotion/rollback, immediate role/model revocation, tenant denials, forced RLS, composite foreign keys, immutable history and binding revisions. Migrations 0001–0011 pass upgrade/downgrade/upgrade. Contract, quarantine, safetensors, training metadata and the operator tool have focused positive/negative checks. See [Sprint 11 evidence](../progress/evidence/SPRINT_11.json).

The AI gateway remains a separate contract app with process-local replay/rate/queue state and no model execution. A trusted per-frame extraction/digest boundary and explicit approved AI-processing policy/notice are still absent; existing whole-recording hashes and recording permission cannot substitute for them. No attempt-scoped AI processing, real biometric enrollment, production inference, distributed HA or capacity is accepted by these results.
