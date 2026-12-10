# Apache-2.0 upstream v1.13.9, built with narrowly documented security updates.
# No model assets. Source checksum and toolchain digest are explicit trust inputs.
FROM mirror.gcr.io/library/golang:1.26.9-alpine@sha256:3082400e369fa24d5fc60bca20edab3f6d604e0c5a690ec66b295eff4dd87ade AS build
ENV GOTOOLCHAIN=local CGO_ENABLED=0 GOMAXPROCS=2
WORKDIR /source
ADD --checksum=sha256:6e5977d4fa61b52257a576257e2da1fe5e710eaf0b66d94233f4653d4f760920 https://codeload.github.com/livekit/livekit/tar.gz/refs/tags/v1.13.9 /tmp/livekit.tar.gz
RUN tar -xzf /tmp/livekit.tar.gz --strip-components=1 -C /source \
    && rm /tmp/livekit.tar.gz
# Keep upstream pins, replace only the vulnerable x/net module. SumDB stays on.
RUN --mount=type=cache,target=/go/pkg/mod \
    go mod edit -require=golang.org/x/net@v0.60.0 \
    && go mod download golang.org/x/net@v0.60.0 \
    && go mod tidy
RUN --mount=type=cache,target=/go/pkg/mod --mount=type=cache,target=/root/.cache/go-build \
    go build -p 2 -trimpath -ldflags="-s -w" -o /out/livekit-server ./cmd/server

FROM scratch
COPY --from=build /out/livekit-server /livekit-server
COPY --from=build /etc/ssl/certs/ca-certificates.crt /etc/ssl/certs/ca-certificates.crt
COPY --from=build /source/LICENSE /source/NOTICE /source/go.mod /source/go.sum /usr/share/neuroproctor-livekit/
USER 65532:65532
EXPOSE 7880 7881 7882/udp 3478/udp
ENTRYPOINT ["/livekit-server"]
