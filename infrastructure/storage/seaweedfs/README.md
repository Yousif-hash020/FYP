# Local patched private storage

The upstream4.48 image contains four HIGH Go findings against the available scanner database. Build the same reviewed source with Go1.26.9 and golang.org/x/net0.60.0, as already used by the private LiveKit build. Advisory sources: [GO-2026-6607](https://pkg.go.dev/vuln/GO-2026-6607), [GO-2026-6609](https://pkg.go.dev/vuln/GO-2026-6609), [GO-2026-6611](https://pkg.go.dev/vuln/GO-2026-6611). No upstream version upgrade or advisory suppression is used.

Acquire upstream commit530be3e37337488ecc34d58441e0bc476e121c93 into an ignored sparse clone containing weed/, telemetry/, go.mod, go.sum and LICENSE. `scripts/prepare_storage_source.py --source <clone> --output artifacts/recovery/seaweedfs-verified-input-v2` verifies the exact commit, every exported Git blob and runtime import roots, then atomically publishes a deterministic source.tar plus receipt. The unrelated38MB root mount.test binary is excluded. The Dockerfile checks the exported archive SHA256 before building. Credentials, the Git directory and unrelated checkout files never enter the image context. Export into a separate directory from any earlier canceled archive process.

Build from the repository root:

```powershell
docker build --build-context upstream=artifacts/recovery/seaweedfs-verified-input-v2 --tag neuroproctor-enterprise-seaweedfs:4.48-security1 infrastructure/storage/seaweedfs
```

The existing local `neuroproctor-enterprise-livekit-build:development` may be supplied through `--build-arg GO_BUILDER=...` to reuse its reviewed toolchain/cache. The build verifies Go1.26.9; record the actual builder/image content hashes with scan and S3 integration results. The default builder is pinned by digest. Runtime contains the static binary, CA roots, upstream license and resolved module manifests, runs nonroot and requires explicit private storage configuration. This is a local test image, not a deployed or HA object store.
