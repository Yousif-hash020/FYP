# Unified AI pipeline architecture

Date: 2026-10-28. Scope: user-authorized complete AI integration work in the existing FYP project. This is an incremental evidence report; complete monitoring integration has NOT passed. Experimental detection requires independently verified per-class F1 >=0.80 plus functional, rights, leakage and security checks. Desired final precision/recall/F1 remains >=0.90. No automated misconduct verdicts.

The existing application remains the owner of authentication, attempts, registry, evidence and review. New `ml/monitoring` modules implement pinned detectors, independent qualification checks, per-session tracking, a bounded webcam worker and an optional official LiveKit RTC transport. They never open the host webcam/microphone. Detector initialization is cached, queues hold one frame, sampling defaults to 0.5s, and expired/revoked work cannot publish late results. Cancellation drains native inference before cleanup.

```mermaid
flowchart TD
    A[Existing attempt and media authority] --> B[Exact short-lived camera lease]
    B --> C[LiveKit video-only transport]
    C --> D[One-frame queue and scheduler]
    D --> E[Per-class experimental qualification]
    E --> F[Phone and person inference]
    F --> G[Session-local temporary tracking]
    G --> H[Existing FrameObservation contract]
    H --> I[Protected publisher port - owning authority wiring pending]
    I --> J[Existing persistence, temporal rules and human review]
    D --> K[Head and pupil diagnostics - disabled alerts]
```

All model gates currently remain closed. `DetectorEvidence` is an operator-supplied verified-evidence object, NOT a new production registry or an authentication authority. It cannot promote models, sign evaluations or replace registry governance. The caller must bind a currently authorized exact lease; a caller-provided Python boolean is not independent authentication proof. Concrete production worker grant/publisher wiring remains pending and is not represented as complete.


Reproduction commands and dependency caveats: [AI_INTEGRATION_COMMANDS.md](AI_INTEGRATION_COMMANDS.md). Current cross-module status: [AI_FINAL_INTEGRATION_STATUS.md](AI_FINAL_INTEGRATION_STATUS.md). Machine evidence is in `ml/reports/`; logs/XML/screenshots are in ignored `artifacts/test-results/`. Unavailable metrics are not zero and unrun workflows are not passed.

Current continuation: private CameraAuthority -> application-owned short-lived CameraJob -> monitoring.application.run_camera_job -> exact-camera RTC worker -> protected observation stream -> worker-only dashboard/temporal queries. Actual initiating identity, media policy/grants, recording permission and durable parent connection are rechecked. Local schema 0026 owns the immutable worker binding. No public worker JWT endpoint, automatic dispatch or analyzed-result admission is enabled. Native repeatability and independent detector qualification remain blockers.
