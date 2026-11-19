# LiveKit AI integration

Latest 2026-10-29 Pakistan-time result: actual LiveKit recording through the existing private Chromium subscriber and encrypted S3 path passes automatic-worker start, Stop, session revocation, a fresh authorized worker after SFU disconnect, protected browser playback and cleanup. Completion/replay also passes after actual SFU container recreation. This is not the separate Egress service. [Release validation](SPRINT25_RELEASE_VALIDATION.md); models/default dispatch remain disabled. Older failures below remain historical.

**Later checkpoint, 2026-10-28:** the failure below was isolated to duplicate loopback-backed Docker NAT candidates and fixed. Ten native recreation cycles and 12 real browser lifecycle/pipeline cases passed. See [RTC investigation](RTC_RELIABILITY.md) and [current status](AI_FINAL_INTEGRATION_STATUS.md). Models remain disabled. The text below preserves the earlier investigation history.

Current hardening continuation: whole API lint/strict typing and the full automated capture matrix pass (8 scenarios / 10 video-only cases). The [current capture report](../../ml/reports/sprint25-capture-browser-v2-20261028.json) retains older failures separately. Models remain disabled.

Current update: 2026-10-28. Native transport has partial success and unresolved repeatability; no production acceptance.

The official Python RTC 1.2.0 subscriber disables automatic subscription, validates room, participant, track, VIDEO and CAMERA before conversion, uses a capacity-one RGB stream, and ends on revocation/disconnect/reconnect. The transport now returns an explicit receipt of requested/excluded track SIDs and decoded camera count. Screen/audio are excluded; no microphone or local webcam is opened.

The default loopback-only SFU produced failed native Windows STUN sends from LAN/virtual-interface candidates. An isolated SFU advertising the host's private WSL virtual-interface address then passed a prerecorded camera probe: 4 NOT_ANALYZED worker observations, zero worker errors, resources released. An initial application-authorized native RTC-to-PostgreSQL case also passed with 2 stored unavailable observations and public/foreign/write/revocation checks. Reports retain those actual successes.

However, recreating that SFU subsequently failed native publisher connection at both 12- and 20-second bounds, including a fresh port. Direct TCP reachability to the private ICE port passed; that is not proof of a working ICE/DTLS/media session. Neither removing the single-peer option nor changing the local port established repeatability. Cause remains unresolved. The current transport receipt/durable-parent-guard revision has NOT passed native RTC. Do not describe connectivity as fixed or treat the initial success as full E2E acceptance.

`scripts/local_native_rtc.py` preserves a bounded opt-in diagnostic fixture: cached image only, loopback signaling, private virtual-interface ICE ports, no firewall edits, fresh report paths, and cleanup of only its own temporary container/config. This is not a reliable deployment recipe. The original compose SFU is unchanged. The optional native database test requires the isolated monitoring Python; normal API test runs do not require CV/RTC dependencies.

`CameraAuthority` supplies private owning grants; `monitoring.application.run_camera_job` binds them to the worker and protected publisher. Independent guard cleanup is required. Automatic dispatch, qualified models, sustained concurrency, native reconnect recovery and authenticated browser/evidence E2E remain open. No JWT is returned to a browser or written to a report.

Primary references: [LiveKit ports](https://docs.livekit.io/transport/self-hosting/ports-firewall/), [Python RTC reference](https://docs.livekit.io/reference/python/livekit/rtc/index.html). The host-specific diagnosis above is measured evidence/inference, not a claim that the SDK documentation guarantees this workaround.
