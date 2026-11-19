# ML contract compatibility addendum — 2026-10-23

This Codex-owned addendum supplements the software-authored
[integration handoff](CODEX_MODEL_INTEGRATION_HANDOFF.md) without replacing it.
Check current source again before integration; Antigravity controls shared edits.

Actual inspected `analysis/contracts.py` accepts task `person_objects` for the
first phone detector, not `mobile_phone_detection`; labels can identify
`mobile_phone`. Schema version is `1`, not `1.0`. ModelManifest requires revision
UUID, task, format (`onnx` or `safetensors`), artifact_sha256, artifact_bytes
(<=256MiB), config_sha256, dataset_manifest_sha256, license_expression,
provenance_sha256, and ordered labels. Do not submit the illustrative manifest
from the earlier handoff as a valid registry import. Its numeric metrics were
examples, not observed results. Experimental pilot validation metrics now exist in `ml/reports/phone-pilot-20261024.json`; no independent model evaluation or acceptance metrics exist.

AnalysisRequest carries institution/attempt/recording/request IDs, policy version,
source camera|screen_share, optional model revision, captured_at/deadline and1–32
ordered frame references. Each has segment_id, PTS, rational timebase and hash.
The runtime must receive authorized decoded frames through owning trusted ports;
it must never open caller-selected URLs or bypass tenant/attempt admission.

Local training checkpoints will use safetensors plus JSON and are not registry
approval. Only accepted artifacts will be packaged for integration after actual
independent image and real-video gates. No deployed inference adapter or accepted
artifact is ready. MODEL_NOT_CONFIGURED/NOT_ANALYZED remain the correct behavior.

Pretrained checkpoint licensing and per-image source licenses are recorded
separately from library code licenses. Official Open Images annotation records
alone do not establish real webcam relevance or known subject/session identity.
Publisher-author grouping is explicitly a conservative proxy, not verified
subject-disjoint evaluation. Any unknown evaluation prerequisite blocks acceptance.
