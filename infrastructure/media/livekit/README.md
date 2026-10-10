# Self-hosted SFU build

Original Apache-2.0 LiveKit v1.13.9 source archive SHA-256
`6e5977d4fa61b52257a576257e2da1fe5e710eaf0b66d94233f4653d4f760920`.
Upstream image index `d0c04791bf63ca8dcea123571827d56ba9504bd57c8d5de60ee03b5408cc3154`
failed Trivy: HIGH CVE-2026-78669 in x/net v0.59.0, HIGH
CVE-2026-78667/78669/97031 in Go 1.26.7. No risk waiver granted.

Rebuild with digest-pinned Go 1.26.9 and x/net v0.60.0, preserving SumDB and
upstream dependency pins; generated go.mod/go.sum and upstream LICENSE/NOTICE
included in final image. Only the selected SFU source is inspected, unrelated
original project's backend/AI remains excluded. Scratch/non-root runtime, no shell,
no public SFU control API; cap/read-only/network limits belong to Compose.
Build uses GOMAXPROCS=2 and -p 2 for local resource bounds. Compile caches are local
and not model artifacts. A completed build or decoded token is not a media PASS.

```powershell
docker build -t neuroproctor-enterprise-livekit:development infrastructure/media/livekit
```

Actual image re-scan and synthetic integration/TURN tests are required before use
as an accepted sprint checkpoint. Never run a real exam or claim 30-stream capacity
from this laptop build. Preserve Apache-2.0 upstream license and NOTICE on distribution.
