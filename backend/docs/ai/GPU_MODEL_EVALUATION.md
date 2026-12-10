# GPU model evaluation

Date: 2026-10-28. Scope: user-authorized complete AI integration work in the existing FYP project. This is an incremental evidence report; complete monitoring integration has NOT passed. Experimental detection requires independently verified per-class F1 >=0.80 plus functional, rights, leakage and security checks. Desired final precision/recall/F1 remains >=0.90. No automated misconduct verdicts.

Actual local GPU: NVIDIA GTX 1650 Ti, 4 GiB; Python 3.12.14, torch 2.9.1+cu126. CUDA tensor execution succeeded before model runs. No external GPU account, paid cloud runtime or Kaggle execution was used. The prompt's assumed GPU-less hardware did not match this execution host.

Phone and person models each executed first on CUDA and then CPU on 12 sampled reference-video frames. A further 62-image phone development evaluation ran on CUDA. No training updates occurred. Peak allocated GPU memory was about 99.7 MiB for YOLO12 and 36.4 MiB for SSDLite during the small functional probes. These short single-worker probes do not establish concurrent-stream capacity or sustained end-to-end throughput.

Evidence: `integration-gpu-environment-20261028.json`, `sania-gpu-functional-20261028.json`, `person-gpu-functional-20261028.json`, and `sania-phone-development-evaluation-20261028.json`. Actual GPU execution: PASS. Fresh independent acceptance evaluation: NOT COMPLETE. No model passed the experimental qualification gate.


Reproduction commands and dependency caveats: [AI_INTEGRATION_COMMANDS.md](AI_INTEGRATION_COMMANDS.md). Current cross-module status: [AI_FINAL_INTEGRATION_STATUS.md](AI_FINAL_INTEGRATION_STATUS.md). Machine evidence is in `ml/reports/`; logs/XML/screenshots are in ignored `artifacts/test-results/`. Unavailable metrics are not zero and unrun workflows are not passed.
