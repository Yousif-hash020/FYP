"""Create an ignored local .env with disposable development credentials."""

from __future__ import annotations

import secrets
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TARGET = ROOT / ".env"


def main() -> int:
    if TARGET.exists():
        print("Local .env already exists; left unchanged")
        return 0

    postgres_password = secrets.token_urlsafe(32)
    rabbitmq_password = secrets.token_urlsafe(32)
    content = "\n".join(
        [
            "NEUROPROCTOR_ENVIRONMENT=development",
            "NEUROPROCTOR_LOG_LEVEL=INFO",
            "NEUROPROCTOR_ALLOWED_ORIGINS=http://localhost:5173",
            "NEUROPROCTOR_POSTGRES_DB=neuroproctor",
            "NEUROPROCTOR_POSTGRES_USER=neuroproctor",
            f"NEUROPROCTOR_POSTGRES_PASSWORD={postgres_password}",
            (
                "NEUROPROCTOR_DATABASE_URL=postgresql+asyncpg://neuroproctor:"
                f"{postgres_password}@postgres:5432/neuroproctor"
            ),
            "NEUROPROCTOR_REDIS_URL=redis://redis:6379/0",
            "NEUROPROCTOR_RABBITMQ_USER=neuroproctor",
            f"NEUROPROCTOR_RABBITMQ_PASSWORD={rabbitmq_password}",
            "VITE_API_BASE_URL=http://localhost:8000/api/v1",
            "VITE_RUNTIME_MODE=demo",
            "VITE_ENABLE_LEGACY_API=false",
            "",
        ]
    )
    TARGET.write_text(content, encoding="utf-8", newline="\n")
    print("Created ignored local .env with disposable credentials")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

