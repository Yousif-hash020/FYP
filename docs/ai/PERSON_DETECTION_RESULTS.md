# Person detection results

Latest release audit reverified the existing artifact hash. Independent precision, recall and F1 remain unmeasured: 184 provisionally plausible images and 72 quarantined images do not constitute admitted exhaustive annotations, cleared rights or an independent webcam holdout. Person remains disabled; no training ran. [Exact blockers](SPRINT25_RELEASE_VALIDATION.md).

Date: 2026-10-28. Scope: user-authorized complete AI integration work in the existing FYP project. This is an incremental evidence report; complete monitoring integration has NOT passed. Experimental detection requires independently verified per-class F1 >=0.80 plus functional, rights, leakage and security checks. Desired final precision/recall/F1 remains >=0.90. No automated misconduct verdicts.

Existing official `ssdlite320_mobilenet_v3_large_coco` weights were reused, SHA256 `a79551df90c79834bcd3bb3845ef9d966b5449a3a9b2833ae8404778ca5d65d2`. Loading uses weights_only=True, backbone downloads disabled, COCO class 1 explicitly selected as person. Twelve real reference-video frames ran on GPU first and CPU second. This establishes runtime compatibility, not person accuracy. No YOLO26 artifact was found in inspected D: ML model storage; historical YOLO26n640 metrics were not reused as current evidence.

Approved person acquisition completed: 256/256 images, 82,959,482 transferred bytes, zero acquisition failures, within 128 MiB/512 MiB. Byte/pixel hashes, geometry and duplicate checks passed mechanically. Codex inspected all 22 contact sheets: 72 images quarantined for visible label/depiction/group/rights problems; 184 have only provisionally plausible labels. Many publisher-absence candidates visibly contain people. The original images, all labels and all rejection reasons remain preserved; no automatic replacements or relabeling occurred. Approximately 90.64 MiB including review artifacts was used at completion.

Individual source licenses remain unverified. Contact-sheet triage is not exhaustive full-resolution count annotation, subject/session identity is unknown and no webcam-domain final holdout exists. The cohort is NOT training-admitted or an acceptance benchmark. Person P/R/F1, multiple-person recall and missed-secondary-person accuracy remain UNMEASURED. Person detection stays disabled. No person training has run.

Evidence: `person-gpu-functional-20261028.json`, `person-cpu-functional-20261028.json`, `person-image-review-completion-20261028.json`, per-page review decisions, and D: acquisition receipts/ledger.


Reproduction commands and dependency caveats: [AI_INTEGRATION_COMMANDS.md](AI_INTEGRATION_COMMANDS.md). Current cross-module status: [AI_FINAL_INTEGRATION_STATUS.md](AI_FINAL_INTEGRATION_STATUS.md). Machine evidence is in `ml/reports/`; logs/XML/screenshots are in ignored `artifacts/test-results/`. Unavailable metrics are not zero and unrun workflows are not passed.
