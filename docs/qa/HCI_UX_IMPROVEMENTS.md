# NeuroProctor HCI/UX improvements

**Date:** 2026-11-11. Changes preserve the existing NeuroProctor visual system and role model.

| Usability problem | HCI principle | Change and user-facing result | Verification |
|---|---|---|---|
| Dashboard claimed the system was active and reported a fixed 99.9 health value, even when real services were not supplying those measurements | Visibility of system status; match to the real world | Dashboard now reads exam/attempt data from current services, labels loading/empty/error states, provides retry, and gives reviewers an honest link to assigned evidence | `Dashboard.test.tsx`; full frontend regression |
| Alerts route called a retired API and assumed localStorage bearer auth, so invigilators could not perform the advertised task in the current application | Consistency; error recovery; least surprise | Alerts now uses cookie-authenticated FastAPI paths and CSRF, shows assignment-limited exams, saved statuses and live connection/reconnect state; retry is available after failures | Service/UI tests and desktop/mobile browser workflows with mocked endpoints |
| Report navigation used a stale legacy screen and wrong role label; current reviewers/admins could not discover the valid report route | Recognition rather than recall; role consistency | Reports is linked for reviewer, exam admin and university admin. Admin users see API-backed exam totals; reviewer-only users are sent to assigned evidence | Role-based browser test plus `Reports.test.tsx` |
| Old report screen mixed incompatible alert counts with “resolved” language and showed no distinction between AI candidates and decisions | Match to real-world meaning; prevent misleading conclusions | Current report labels AI flags, pending review, human-verified anomalies and appeals separately and displays the backend distinction notice | `Reports.test.tsx` |
| Settings showed decorative controls and a save button that did not persist anything | Visibility of system status; error prevention | Replaced the controls with a direct unavailable-state message and a clear statement that nothing was saved | `Settings.test.tsx` |
| Evidence deletion could be permanent but started immediately on click | Error prevention and user control | Delete asks for explicit confirmation; cancel has no service call and confirmation displays the returned state | `EvidenceReview.test.tsx` |
| Navigation used an incorrect admin role key, hid working Alerts/Reports, and icon-only collapsed links/logout/menu lacked reliable accessible names | Consistency; accessibility | Navigation roles now match the authorization schema; collapsed links and logout have accessible names/titles; topbar announces expand/collapse state | Desktop/mobile browser checks; keyboard Enter activates the Alerts link |
| Alert/report/dashboard pages did not clearly separate recoverable errors from empty datasets | Help users recognize and recover from errors | These pages render loading and empty states separately from errors and provide a retry action | Relevant component tests |

The Alerts workflow was checked at 390 px (phone), 768 px (tablet-width) and 1280 px (desktop) in Chromium and did not produce horizontal document overflow. Playwright also activated the route with keyboard Enter. This is not a complete responsive or WCAG 2.2 AA certification.

## Existing workflows retained

Exam configuration still uses native required fields, local-time date entry converted to UTC, revision-aware policy changes, explicit close confirmation and supervised alternatives. Enrollment withdrawal still requires confirmation. Attempt transitions remain server-driven. The fixes did not enable AI observations or add automated misconduct decisions.

## Remaining usability work

Settings and profile editing have no connected backend functionality. Settings now says so; profile remains read-only because the identity provider owns the claims. The Reports page currently lists the first 20 exams without paging, and alerts are capped at 200 per request. Contrast ratios, full keyboard paths through all dialogs, screen-reader output, text zoom and physical tablet testing remain unaudited while the external environment is unavailable.
