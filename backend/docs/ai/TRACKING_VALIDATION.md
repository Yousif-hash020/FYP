# Tracking validation

Date: 2026-10-28. Scope: user-authorized complete AI integration work in the existing FYP project. This is an incremental evidence report; complete monitoring integration has NOT passed. Experimental detection requires independently verified per-class F1 >=0.80 plus functional, rights, leakage and security checks. Desired final precision/recall/F1 remains >=0.90. No automated misconduct verdicts.

A bounded class-aware IoU tracker was implemented as a conservative baseline in `ml/monitoring/tracking.py`. It performs one-to-one matching, separates phone/person classes, expires tracks after gaps, bounds retained tracks and rejects non-increasing timestamps/invalid boxes. Each tenant/attempt/participant/session has its own tracker. IDs are temporary, not biometric identity. A person is not automatically marked as the enrolled student; phone ownership remains UNKNOWN_OWNERSHIP.

Focused tests cover stable associations, class isolation, expiry, invalid chronology, session cleanup and bounded sessions. Real trajectory ground truth, ID switches, occlusion robustness, phone continuity, person-count accuracy and IDF1 have NOT been measured. Historical IDF1 49.5% is not reused. ByteTrack was not installed or claimed benchmarked. This baseline cannot be described as a validated tracker for real examinations.


Reproduction commands and dependency caveats: [AI_INTEGRATION_COMMANDS.md](AI_INTEGRATION_COMMANDS.md). Current cross-module status: [AI_FINAL_INTEGRATION_STATUS.md](AI_FINAL_INTEGRATION_STATUS.md). Machine evidence is in `ml/reports/`; logs/XML/screenshots are in ignored `artifacts/test-results/`. Unavailable metrics are not zero and unrun workflows are not passed.
