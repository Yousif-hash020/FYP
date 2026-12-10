# Local synthetic media development

Sprint 07 full engineering gates passed at `039aae1`; consult its hashed evidence
and progress record for exact scope. This is not university deployment approval.
No real people, biometric data, recordings, AI inference or production deployment.

```powershell
python scripts/generate_dev_env.py
python scripts/tasks.py dev
python scripts/tasks.py verify-sprint --sprint 07
```

The task runner merges `compose.yml` with `media.yml`, builds the patched SFU/API/
guard, migrates local PostgreSQL and starts bounded development profiles. Docker
must run. The media profile consumes ~640 MiB container limits plus existing stack.
RabbitMQ remains stopped until needed. Laptop tests use two synthetic 320x240
canvas publishers at 10 fps; this is not the 30-student 480p capacity target.

Media keys are independent ignored disposable `.env` values. Never print Compose
resolved configuration, tokens, cookies or credential-bearing process environments.
No SFU key is a VITE variable or browser response. All host mappings are loopback;
control 7880/TCP, RTC 7881/TCP and 7882/UDP, TURN 3478/UDP, relay 30000–30049/UDP.
These are local NAT fixtures, not authorized remote-student/TLS/TURN deployment.
Web container still denies physical camera/microphone until disclosed student
permission integration in Sprint 08. Synthetic canvas tests need no hardware.

## Diagnosis and verification

For the Windows **host API/native RTC** topology, run `apps/api/.venv/Scripts/python.exe scripts/prepare_windows_media.py --start`, then `apps/api/.venv/Scripts/python.exe scripts/serve_local_api.py`. The helper resolves the private WSL virtual interface and uses the additional `media-windows.yml` override. Signaling stays on loopback; ICE/TURN also map that exact private interface. Duplicate loopback candidates must stay disabled under Docker NAT. No firewall, physical-LAN mapping or database migration is performed. See [current RTC investigation and results](../ai/RTC_RELIABILITY.md). The all-loopback mapping described above remains the generic browser/container fixture.

```powershell
docker compose --env-file .env -f infrastructure/compose/compose.yml -f infrastructure/compose/media.yml --profile infra --profile media up -d postgres livekit
uv run --project apps/api python scripts/authorization_integration.py --mode media --preserve
# Optional narrower diagnostic; not a substitute for full 07 regression:
uv run --project apps/api python scripts/authorization_integration.py --mode media-browser --preserve
python scripts/tasks.py test-security
python scripts/tasks.py test-images
```

With `--preserve`, fixtures create fresh UUID-prefixed synthetic test databases,
upgrade only and retain them. Do not omit this flag under the current no-destructive-database instruction. They spawn an independent
guard process in a private temporary directory and run actual browser/SFU tests.
No synthetic SDK/HTTP mocks count as real media evidence. SDK native build contracts
are a separate mandatory `npm run test:media-sdk` gate. Native SDK dependency drift
must fail verification; review the complete new SDK before updating a digest.

## Failure states and recovery

- `MEDIA_NOT_CONFIGURED`: disabled/default or missing operator configuration.
- `MEDIA_DISABLED_BY_POLICY`: exam has no approved capture sources; no student or
  viewer connection is issued. It is not a detection or misconduct result.
- `MEDIA_GUARD_UNAVAILABLE`: no fresh independent guard heartbeat/storage; deny joins,
  terminate existing gateway access and recover guard, never bypass it.
- `MEDIA_CONTROL_UNAVAILABLE`: failed private SFU HTTP control; journaled removal is
  pending. Alert on coverage loss; do not report successful removal or recording.
- `MEDIA_GRANT_EXPIRED` / `MEDIA_GRANT_USED`: obtain a fresh authorized grant; never
  replay a terminal ID or expose/reforward SFU refreshed credentials.
- Device/session/policy/assignment conflict: current ownership/rights are required;
  supervised exam recovery is separate and not an automatic misconduct finding.
- Missing weights: `NOT_ANALYZED`; recording: `NOT_IMPLEMENTED` until Sprint 10.

The guard journal lives in named `media-journal`, private mode 0700 directory/0600
file under UID/GID 10001. Guard and API share only this private volume; guard has
no DB/Redis credentials. On Windows host fixtures, use the operator's private NTFS
directory, never a shared folder. Encryption-at-rest/NTFS/backup operational
acceptance and external TLS remain university release gates, not local test claims.

Do not delete a journal while SFU is running. Graceful disconnect marks removal;
guard retries failure and reconciles pending entries before becoming ready after
restart. Metadata cap is fail-closed at 20,000 entries; no automatic history loss.
An operator must drain/stop SFU before an offline archived journal rotation. Alerts,
retention controls and institution-approved long-term operational storage evolve
in their owning sprints. Keep one API worker for the accepted local topology.

## Rollback

Stop/drain local media and API before rolling back 0008. `docker compose ... down`
without `-v` preserves named volumes; do not discard credentials or the journal.
Only an explicitly disposable development DB may be downgraded to 0007: this loses
media metadata and is not a backup/restore procedure. Never downgrade a university
database without a separately approved backup/recovery/migration plan.

Independent pentest, campus network/privacy/browser acceptance, resource measurements
on authorized university infrastructure and model approval remain pending. Guard
failure is a coverage warning, never a reason to invalidate the student's exam.
