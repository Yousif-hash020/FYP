# SeaweedFS 4.48 / Apache-2.0, same upstream implementation with Go security fixes.
# The named upstream context is produced by scripts/prepare_storage_source.py.
ARG GO_BUILDER=mirror.gcr.io/library/golang:1.26.9-alpine@sha256:3082400e369fa24d5fc60bca20edab3f6d604e0c5a690ec66b295eff4dd87ade
FROM ${GO_BUILDER} AS build
ENV GOTOOLCHAIN=local CGO_ENABLED=0 GOMAXPROCS=2 GOMEMLIMIT=1536MiB
WORKDIR /seaweedfs
COPY --from=upstream /source.tar /tmp/source.tar
RUN test "$(go env GOVERSION)" = "go1.26.9" \
    && echo "ff5f381396f5c51ff6584a75ada295402edd5ab42bd54287b6b940e24f8625f4  /tmp/source.tar" | sha256sum -c - \
    && tar -xf /tmp/source.tar -C /seaweedfs \
    && rm /tmp/source.tar
# Matches the reviewed fixes already used for the private LiveKit build.
# Go's checksum database remains enabled; preserve resolved module manifests.
RUN --mount=type=cache,target=/go/pkg/mod \
    go mod edit -require=golang.org/x/net@v0.60.0 \
    && go mod download golang.org/x/net@v0.60.0
RUN --mount=type=cache,target=/go/pkg/mod --mount=type=cache,target=/root/.cache/go-build \
    go build -mod=mod -p 2 -trimpath -ldflags="-s -w" -o /out/weed ./weed

FROM scratch
COPY --from=build /out/weed /weed
COPY --from=build /etc/ssl/certs/ca-certificates.crt /etc/ssl/certs/ca-certificates.crt
COPY --from=build /seaweedfs/LICENSE /seaweedfs/go.mod /seaweedfs/go.sum /usr/share/neuroproctor-seaweedfs/
LABEL org.opencontainers.image.source="https://github.com/seaweedfs/seaweedfs" \
      org.opencontainers.image.revision="530be3e37337488ecc34d58441e0bc476e121c93" \
      org.opencontainers.image.version="4.48-security1" \
      org.opencontainers.image.licenses="Apache-2.0"
USER 65532:65532
EXPOSE 8333
ENTRYPOINT ["/weed"]
