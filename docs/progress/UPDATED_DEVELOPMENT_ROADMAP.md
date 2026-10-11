# Authoritative development roadmap

The [consolidated handover](../specifications/NEUROPROCTOR_AUTHORITATIVE_HANDOVER.md) is the only controlling scope. [Reconciliation](SPRINT_RECONCILIATION_MATRIX.md) records actual implementation. Historical project roadmaps and old master links are context only.

Current sequence: restore exact development tooling → reverify 01–07 and repair only demonstrated prerequisites → rebuild missing 08 capture → 09 assigned invigilator console → 10 private recording → 11 AI contracts/registry and fresh training infrastructure → 12 consented enrollment → 13 continuous verification → 14 presentation-attack/media integrity → 15 detection/tracking/pose → 16 temporal rules → 17 incidents → 18 assigned alerts → 19 human review/appeals → 20 scoped reports → 21 evidence-grounded intelligence → 22 SIS/LMS → 23 privacy lifecycle → 24 reliability/capacity → 25 hardening/release/FYP.

Every sprint requires exact requirements-to-code/tests, dependency versions, actual results, remaining blockers and evidence before acceptance. Maintain existing `docs/progress/SPRINT_XX.md` convention and historical ledger; new reports distinguish fresh software verification from old acceptance. Update README and `docs/FINAL_PROJECT_IMPLEMENTATION_REFERENCE.md` with current factual status. Model cards start with actual AI artifacts, not fabricated baseline results.

Keep the modular API, tenant/resource authorization and PostgreSQL forced RLS, Keycloak browser identity, private SFU/TURN media and independent expiry guard. Raw media never travels through ordinary API WebSockets/base64. Future authenticated inference is isolated and bounded; recording/evidence stay private with audited access. Alerts and model observations are review inputs, never automatic sanctions.

Software and model tracks remain separate: SOFTWARE_IMPLEMENTED, SOFTWARE_VERIFIED, AI_CONTRACT_ONLY, AI_MODEL_EXPERIMENTAL, AI_MODEL_ACCEPTED, BLOCKED. Models below preregistered independent gates remain unaccepted while unrelated contract work can proceed.

No dataset acquisition or GPU training before Sprint 11 infrastructure and approved resource budget. No large download, long GPU job, real student data, remote publication or production operation without its specific authorization. Ordinary local development is already authorized; do not create routine approval checkpoints.
