# Frontend AI integration

Date: 2026-10-28. Scope: user-authorized complete AI integration work in the existing FYP project. This is an incremental evidence report; complete monitoring integration has NOT passed. Experimental detection requires independently verified per-class F1 >=0.80 plus functional, rights, leakage and security checks. Desired final precision/recall/F1 remains >=0.90. No automated misconduct verdicts.

The existing LiveViewerTile now includes AIObservationPanel without redesigning the dashboard or media controller. It reads the latest authorized camera observation, displays actual stored phone/person/pose state, clears stale results on errors/attempt changes, aborts requests on cleanup and pauses polling while hidden. Missing capability is Unknown, not zero persons or a phone-free result. Stored media time is labeled explicitly; it does not pretend to establish a currently live inference feed.

Media and AI status elements have distinct accessible labels; dependent monitoring browser selectors were updated. Three focused panel tests and existing monitoring/media tests passed (16 total in the selected frontend run). TypeScript checking and application build passed. ESLint's existing configuration ignores TS/TSX files; that invocation is NOT a passed TypeScript lint check. Python lint passed on changed/new inference and backend files.

agent-browser 0.40.0 with an isolated Edge session checked the real component with unavailable backend data at desktop and 390x844 mobile. It showed Unknown states, no horizontal overflow (scrollWidth=390), and no fabricated events. Screenshots: `artifacts/test-results/ai-panel-desktop-20261028.png`, `ai-panel-mobile-20261028.png`. This isolated preview is not an authenticated end-to-end dashboard test. New incident/evidence review buttons and a real qualified event stream are not claimed integrated.


Reproduction commands and dependency caveats: [AI_INTEGRATION_COMMANDS.md](AI_INTEGRATION_COMMANDS.md). Current cross-module status: [AI_FINAL_INTEGRATION_STATUS.md](AI_FINAL_INTEGRATION_STATUS.md). Machine evidence is in `ml/reports/`; logs/XML/screenshots are in ignored `artifacts/test-results/`. Unavailable metrics are not zero and unrun workflows are not passed.

Current continuation: dashboard requests worker_only=true and source=camera. Authenticated browser metadata cannot masquerade as protected AI state. Five selected panel/monitoring tests and TypeScript typecheck passed after this filter. No new browser screenshot or authenticated real-event E2E is claimed.
