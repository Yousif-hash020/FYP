FROM python:3.13.9-slim@sha256:326df678c20c78d465db501563f3492d17c42a4afe33a1f2bf5406a1d56b0e86 AS runtime

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PATH="/app/.venv/bin:$PATH"

RUN groupadd --system --gid 10001 neuroproctor \
    && useradd --system --uid 10001 --gid neuroproctor --home-dir /nonexistent neuroproctor
WORKDIR /app
RUN pip install --no-cache-dir uv==0.12.20
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project
COPY src ./src
RUN uv sync --frozen --no-dev
USER 10001:10001
EXPOSE 8000
CMD ["uvicorn", "neuroproctor.main:app", "--host", "0.0.0.0", "--port", "8000", "--no-access-log"]

