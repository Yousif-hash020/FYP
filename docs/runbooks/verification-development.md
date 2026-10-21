# Verification metadata development

Sprint 13 currently provides own-attempt notice/choice and durable scheduling metadata. It performs no capture, template decryption, face comparison or identity decision. Both the private core and public responses remain `NOT_ANALYZED`, with `capture_available=false` and `automatic_action=NONE`.

An exam policy may contain optional `verification` settings: `enabled` defaults to false, with a distinct notice, institutional basis digest/expiry, cadence, cooldown, maximum attempts and request lifetime. Old policies with no settings remain disabled. Existing exam authorization, immutable policy versions, supervised alternatives and the policy freeze after start are preserved. Enabled writes require a current declared basis. Persisted expired policies remain readable; expiry denies processing without preventing decline or withdrawal. A declaration is not independent legal verification.

Enrollment consent covers retaining an identity reference. Continuous verification has a separate participant choice bound to the exact exam verification notice/version/digest. Choosing one does not choose the other. Both current choices are required before a check can be scheduled. Withdrawal here revokes verification choice; reference removal remains in the enrollment page/API.

| API | Behavior |
| --- | --- |
| GET `/api/v1/verification/attempts/{id}` | Current own student, directory and exam membership; notice, choice, schedule revision and five most recent check summaries; no row created on first read |
| POST `/api/v1/verification/attempts/{id}/commands` | Same owner, cookie/origin/CSRF; command UUID, expected schedule revision and a strict action |

Actions are `CHOOSE_BIOMETRIC`, `CHOOSE_ASSISTED`, `DECLINE`, `WITHDRAW` and `CHECK`. Biometric choice supplies `policy_version` and `notice_sha256`. Only `CHECK` supplies `device_id` and `lease_generation`; it must match the real session fingerprint and a current acknowledged pre-exam/active attempt within the server window. Metadata reads and choice withdrawal remain available after exam closure to an otherwise eligible owner. This does not bypass revoked membership, directory or login authorization.

No caller can supply tenant/student identity, a trigger type, a reconnect counter, an outcome, score, frame or embedding. Triggers are derived from attempt-owned state: check-in/ready uses PRE_EXAM; active cadence uses server time; the latest current-policy unexpired staff request supplies its immutable ID; genuine DISCONNECTED-to-ACTIVE REJOIN events establish reconnect identity/generation. An ACTIVE rejoin retry creates no such event. Acknowledging a staff request remains `NOT_PERFORMED`, never identity verification.

Migration `0013` adds three forced-RLS tables with composite attempt/student/exam/tenant foreign keys. Schedule updates, immutable command/check receipts and resource-authorized audit commit together under the authorization tenant lock. Replays return current metadata without restoring choices or consuming dispatch budget. Optimistic revisions reject concurrent stale commands. The total 64-dispatch cap and cooldown survive choice/context resets and application reconstruction; check summaries are bounded to five. A 254-command normal budget reserves two terminal-choice commands within a total 256. Full receipt metadata is retained for audit; it contains no vectors or images.

The enrollment-owned adapter checks the real transaction principal and current choice/policy/basis/expiry. Its optional reference projection returns metadata only and never selects nonce/ciphertext. Registry lookup accepts explicit task scope without fabricated frame/recording requests. A valid accepted registry revision would still return `MODEL_RUNTIME_UNAVAILABLE`: the application has no executable verification runtime. With no accepted model/catalog it returns `MODEL_NOT_CONFIGURED`. No reference lookup or decryption follows either absence state.

Cadence advances only when an authorized owner submits CHECK. There is no unattended timer, capture worker or automatic browser polling in this slice. The verification notice/editor/controls have not been added to the frontend. Real frame provenance, accepted quality/embedding models, calibration, subject-disjoint evaluation, model execution and institutional/participant authorization remain open. No runtime result may be promoted from metadata acceptance to a successful identity claim.

Run focused disposable-database checks using the installed project tools:

```powershell
$env:PATH=(Join-Path $env:APPDATA 'Python\Python314\Scripts')+';'+$env:PATH
apps/api/.venv/Scripts/python.exe -X utf8 scripts/authorization_integration.py --mode verification
```

The runner applies migrations, rehearses downgrade-to-base/upgrade, runs only the three verification integration cases and removes only its newly created database. Tests use synthetic accounts/approvals and an operator-adjusted disposable exam window, without bypassing the public policy freeze. Source-bound results, earlier fixture failures and the hashed archive are in [Sprint 13 evidence](../progress/evidence/SPRINT_13.json). Rollback discards these local metadata tables and is not a real-data migration procedure.
