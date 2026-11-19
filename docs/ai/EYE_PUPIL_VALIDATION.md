# Eye and pupil validation

Latest release check: five drawn-pupil directional cases plus binocular conflict, closed eyes and missing dark-region rejection pass within the 16-case geometry probe. These synthetic labeled geometries do not qualify human gaze accuracy or assign confidence. [Release validation](SPRINT25_RELEASE_VALIDATION.md); diagnostics/alerts remain disabled.

Date: 2026-10-28. Scope: user-authorized complete AI integration work in the existing FYP project. This is an incremental evidence report; complete monitoring integration has NOT passed. Experimental detection requires independently verified per-class F1 >=0.80 plus functional, rights, leakage and security checks. Desired final precision/recall/F1 remains >=0.90. No automated misconduct verdicts.

`monitoring.face` estimates coarse dark-region direction from separate eye geometries. Each eye uses its own width/height; open-eye aspect, contrast, bounded crop, pupil-region size and binocular consistency checks return UNKNOWN on ambiguous/closed/unusable regions. No source global state is reused. These are heuristics, not precise gaze tracking, and no probability/confidence is fabricated.

The same 23 decoded reference frames exercised the CPU path; the report records estimated direction or UNKNOWN. Blink/empty-eye rejection has a focused synthetic geometry test. The video overlays are not independent ground truth, so directional accuracy, glasses performance, class-wise F1 and false-direction rate are UNMEASURED. Upstream gaze default/coordinate issues were not blindly copied. Head and eye estimates remain disabled diagnostics with no high-confidence monitoring alerts.

Evidence: `face-diagnostics-functional-20261028.json` and `ml/monitoring_tests/test_monitoring.py`. No eye/gaze model was trained.


Reproduction commands and dependency caveats: [AI_INTEGRATION_COMMANDS.md](AI_INTEGRATION_COMMANDS.md). Current cross-module status: [AI_FINAL_INTEGRATION_STATUS.md](AI_FINAL_INTEGRATION_STATUS.md). Machine evidence is in `ml/reports/`; logs/XML/screenshots are in ignored `artifacts/test-results/`. Unavailable metrics are not zero and unrun workflows are not passed.
