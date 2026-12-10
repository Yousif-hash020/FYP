# AI compatibility fixes

Date: 2026-10-28. Scope: user-authorized complete AI integration work in the existing FYP project. This is an incremental evidence report; complete monitoring integration has NOT passed. Experimental detection requires independently verified per-class F1 >=0.80 plus functional, rights, leakage and security checks. Desired final precision/recall/F1 remains >=0.90. No automated misconduct verdicts.

Implemented and checked:

- Replaced upstream hardcoded paths/class assumptions with exact hash-bound loaders and inspected class mapping.
- Used reviewed safe_globals with weights_only=True; invalid 2-byte YOLOv8 placeholder rejected before deserialization.
- Normalized RGB/BGR and bounding-box layout; reject nonfinite boxes, count/drop collapsed candidates exposed at low confidence.
- Adapted old checkpoint args to installed predictor task arguments; no arbitrary upstream imports or broad dependency downgrade.
- Replaced overlapping upstream OpenCV dependencies with one opencv-python 4.12.0.88 distribution, satisfying Ultralytics metadata. Final pip check: no broken requirements.
- Isolated new packages from the existing API/ML environments. Reused existing CUDA torch/torchvision binaries via explicit local .pth paths, without reinstalling multi-GiB frameworks.
- Fixed scoped session/calibration/UNKNOWN handling and bounded/copy-owned camera frame queues.
- Added capability availability and propagated it through backend contracts, generated OpenAPI/TypeScript and frontend consumers.
- Fixed temporal gap/unknown/capability handling and updated accessible media-status selectors.
- Security scan initially found 12 advisories across pip/requests/urllib3. Installed pip 26.2, requests 2.33.0 and urllib3 2.8.0. Final local-runtime scan covered 26 distributions and reported zero known advisories. This scan excludes inherited application/framework distributions and is not a complete workstation security audit.

Unresolved: native RTC peer connection timeout; source/checkpoint rights; trustworthy new independent acceptance labels; concrete application worker grant/publisher wiring. No silent security bypass or model promotion was applied.


Reproduction commands and dependency caveats: [AI_INTEGRATION_COMMANDS.md](AI_INTEGRATION_COMMANDS.md). Current cross-module status: [AI_FINAL_INTEGRATION_STATUS.md](AI_FINAL_INTEGRATION_STATUS.md). Machine evidence is in `ml/reports/`; logs/XML/screenshots are in ignored `artifacts/test-results/`. Unavailable metrics are not zero and unrun workflows are not passed.

Latest-query regression: the added real PostgreSQL check exposed a batch timestamp tie. The query now orders by server insertion time, then descending media PTS, then row ID; this avoids selecting a random earlier frame from the same batch. The failed first check is retained in ai-observation-database-filtered-20261028.log; the corrected run is recorded separately.

Current continuation: added server-owned protected camera jobs and schema 0026; public observation metadata is excluded from AI consumers. Local development migration applied after private backup with unchanged row counts. A private WSL-interface SFU initially allowed native video, but subsequent recreation failed even with TCP reachability, a fresh port and a 20-second bound. This remains unresolved; no firewall or production configuration was loosened.
