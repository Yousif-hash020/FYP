FROM mirror.gcr.io/library/python:3.13-alpine@sha256:2d9aefe2fef018a7eb2c13064c89c71929800fd2e5dccdbf52ea5da5bb8d929a AS runtime

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PATH="/app/.venv/bin:$PATH"

RUN for build_try in 1 2 3; do \
      apk upgrade --no-cache && break; \
      if [ "$build_try" -eq 3 ]; then exit 1; fi; \
      sleep 2; \
    done \
    && addgroup -S -g 10001 neuroproctor \
    && adduser -S -D -H -u 10001 -G neuroproctor neuroproctor \
    && mkdir -p /var/lib/neuroproctor/media \
    && chown 10001:10001 /var/lib/neuroproctor/media \
    && chmod 0700 /var/lib/neuroproctor/media
WORKDIR /app
RUN pip install --no-cache-dir uv==0.12.20
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project
COPY src ./src
RUN uv sync --frozen --no-dev
RUN pip uninstall -y pip
USER 10001:10001
EXPOSE 8000
CMD ["uvicorn", "neuroproctor.main:app", "--host", "0.0.0.0", "--port", "8000", "--no-access-log"]

