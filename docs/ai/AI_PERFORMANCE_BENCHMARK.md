# AI performance benchmark

Latest 2026-10-29 Pakistan-time software measurement: v7 real recording/worker scenarios delivered two protected unavailable observations in 1.875 to 2.328 seconds from the command. The post-SFU-recreation repeat took 2.890 seconds; recreation/readiness took 19.766 seconds. This is local synthetic service latency, not AI inference throughput or capacity. [Release validation](SPRINT25_RELEASE_VALIDATION.md). Earlier detector probe measurements below are unchanged.

Date: 2026-10-28. Scope: user-authorized complete AI integration work in the existing FYP project. This is an incremental evidence report; complete monitoring integration has NOT passed. Experimental detection requires independently verified per-class F1 >=0.80 plus functional, rights, leakage and security checks. Desired final precision/recall/F1 remains >=0.90. No automated misconduct verdicts.

Short functional probes, 12 sampled upstream phone-demo frames per detector/device. First inference excluded from warm calculations; initialization/loading recorded separately. Each module ran separately, with two CPU threads. These are measured warm inference rates, not full pipeline or concurrent capacity.

| Detector | Device | Warm FPS | P50 ms | P95 ms |
|---|---|---:|---:|---:|
| Imported YOLOv12s phone, 640px | GTX 1650 Ti | 32.30 | 29.59 | 38.93 |
| Imported YOLOv12s phone, 640px | CPU | 5.05 | 196.77 | 208.02 |
| Existing COCO SSDLite person, 320px | GTX 1650 Ti | 16.25 | 61.14 | 65.93 |
| Existing COCO SSDLite person, 320px | CPU | 13.13 | 76.56 | 80.87 |

The GPU person measurement being slower than its short CPU counterpart is retained as observed; no result was removed to favor a device. Inputs are real demo frames without independent labels. Functional reports record initialization time, per-frame latencies, allocated GPU peak and process RSS at completion. RSS at completion is NOT peak RAM. Sustained combined throughput, queue load, CPU utilization under concurrency, 30-stream capacity and full end-to-end P50/P95 remain UNMEASURED. Tracking/head processing were not included in this table. No ONNX/OpenVINO/quantized export or accuracy equivalence is claimed.


Reproduction commands and dependency caveats: [AI_INTEGRATION_COMMANDS.md](AI_INTEGRATION_COMMANDS.md). Current cross-module status: [AI_FINAL_INTEGRATION_STATUS.md](AI_FINAL_INTEGRATION_STATUS.md). Machine evidence is in `ml/reports/`; logs/XML/screenshots are in ignored `artifacts/test-results/`. Unavailable metrics are not zero and unrun workflows are not passed.
