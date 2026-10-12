# Live monitoring

An administrator assigns the invigilator to an exam through the existing exam workflow. The invigilator opens Live Monitoring, selects that assigned exam and chooses View live on an ACTIVE, current-policy attempt. At most four tiles remain visible. Search/filter applies to the fetched attempt page; pagination stops the previous page's viewers. Camera and Screen choose the displayed source. Listen explicitly enables one student's microphone. Low bandwidth requests lower quality/FPS; actual delivery depends on the publisher and network. Closing a tile, hiding the page, navigating or losing authorization releases its viewer resources.

Messages and supervised review requests are disabled by default. Enable the disclosed policy before the exam starts when authorized. The student must acknowledge that policy through the existing workflow. Staff enter a message/reason in the tile; students see requests in their own active attempt and can acknowledge receipt. This never marks identity as verified. Current authorization is checked on every request; metadata administrators and other students cannot read or send these notices.

Core checks:

```powershell
# Set the installed uv directory on PATH, as in the local setup runbook.
apps/api/.venv/Scripts/python.exe -X utf8 scripts/authorization_integration.py --mode monitoring
apps/api/.venv/Scripts/python.exe -X utf8 scripts/authorization_integration.py --mode monitoring-requests
# From apps/web:
npm exec -- vitest run src/services/liveViewer.test.ts src/pages/LiveMonitoring.test.tsx src/components/LiveRequestsPanel.test.tsx --pool=threads --maxWorkers=1
```

The first command uses synthetic canvas camera/screen tracks and actual local API/PostgreSQL/SFU services. The second tests the request flow and denials against a disposable database. They create and remove only their newly owned test database. `playwright.monitoring-visual.config.ts` separately uses mocked API responses to inspect layout; it is not a security/integration substitute.

No recording or AI analysis occurs. Physical microphone playback, full native mobile behavior, bandwidth savings and production capacity are not established by the current smoke. See the source/run/hash record in [Sprint09 evidence](../progress/evidence/SPRINT_09.json).
