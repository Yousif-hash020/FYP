FROM mirror.gcr.io/library/postgres:17-alpine@sha256:b0f9560a2de083e2cc7382e75f808c7381a32852a7ec49117deedb300e552b24
# Run directly as the packaged postgres account. The root-only gosu helper is
# unused in this deployment and its embedded Go runtime is vulnerable.
RUN apk upgrade --no-cache && rm /usr/local/bin/gosu
USER postgres
