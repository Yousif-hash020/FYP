"""Create an ignored local .env with disposable development credentials."""

from __future__ import annotations

import secrets
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TARGET = ROOT / ".env"


def main() -> int:
    if TARGET.exists():
        existing = TARGET.read_text(encoding="utf-8")
        migrated = existing.replace(
            "NEUROPROCTOR_ALLOWED_ORIGINS=http://localhost:5173",
            'NEUROPROCTOR_ALLOWED_ORIGINS=["http://localhost:5173"]',
        ).replace(
            "VITE_API_BASE_URL=http://localhost:8000/api/v1",
            "VITE_API_BASE_URL=/api/v1",
        )
        additions = []
        identity_defaults = {
            "NEUROPROCTOR_LIVEKIT_API_KEY": "np" + secrets.token_hex(10),
            "NEUROPROCTOR_LIVEKIT_API_SECRET": secrets.token_urlsafe(48),
            "NEUROPROCTOR_APP_DB_PASSWORD": secrets.token_urlsafe(32),
            "NEUROPROCTOR_OIDC_ISSUER": "http://localhost:8081/realms/neuroproctor",
            "NEUROPROCTOR_OIDC_CLIENT_ID": "neuroproctor-web",
            "NEUROPROCTOR_OIDC_REDIRECT_URI": (
                "http://localhost:5173/api/v1/auth/callback"
            ),
            "NEUROPROCTOR_OIDC_BACKCHANNEL_BASE_URL": "http://keycloak:8080",
            "NEUROPROCTOR_KEYCLOAK_ADMIN": "local-admin",
            "NEUROPROCTOR_KEYCLOAK_ADMIN_PASSWORD": secrets.token_urlsafe(32),
        }
        for key, value in identity_defaults.items():
            if f"{key}=" not in existing:
                additions.append(f"{key}={value}")
        if additions or migrated != existing:
            updated = migrated.rstrip() + "\n"
            if additions:
                updated += "\n".join(additions) + "\n"
            TARGET.write_text(updated, encoding="utf-8", newline="\n")
            print("Added missing identity settings to ignored local .env")
        else:
            print("Local .env already contains identity settings; left unchanged")
        return 0

    postgres_password = secrets.token_urlsafe(32)
    rabbitmq_password = secrets.token_urlsafe(32)
    keycloak_password = secrets.token_urlsafe(32)
    app_db_password = secrets.token_urlsafe(32)
    content = "\n".join(
        [
            "NEUROPROCTOR_ENVIRONMENT=development",
            "NEUROPROCTOR_LOG_LEVEL=INFO",
            "NEUROPROCTOR_MEDIA_ENABLED=false",
            "NEUROPROCTOR_LIVEKIT_URL=http://127.0.0.1:7880",
            "NEUROPROCTOR_LIVEKIT_API_KEY=np" + secrets.token_hex(10),
            "NEUROPROCTOR_LIVEKIT_API_SECRET=" + secrets.token_urlsafe(48),
            'NEUROPROCTOR_ALLOWED_ORIGINS=["http://localhost:5173"]',
            "NEUROPROCTOR_POSTGRES_DB=neuroproctor",
            "NEUROPROCTOR_POSTGRES_USER=neuroproctor",
            f"NEUROPROCTOR_POSTGRES_PASSWORD={postgres_password}",
            f"NEUROPROCTOR_APP_DB_PASSWORD={app_db_password}",
            (
                "NEUROPROCTOR_DATABASE_URL=postgresql+asyncpg://neuroproctor:"
                f"{postgres_password}@postgres:5432/neuroproctor"
            ),
            "NEUROPROCTOR_REDIS_URL=redis://redis:6379/0",
            "NEUROPROCTOR_OIDC_ISSUER=http://localhost:8081/realms/neuroproctor",
            "NEUROPROCTOR_OIDC_CLIENT_ID=neuroproctor-web",
            "NEUROPROCTOR_OIDC_REDIRECT_URI=http://localhost:5173/api/v1/auth/callback",
            "NEUROPROCTOR_OIDC_BACKCHANNEL_BASE_URL=http://keycloak:8080",
            "NEUROPROCTOR_KEYCLOAK_ADMIN=local-admin",
            f"NEUROPROCTOR_KEYCLOAK_ADMIN_PASSWORD={keycloak_password}",
            "NEUROPROCTOR_RABBITMQ_USER=neuroproctor",
            f"NEUROPROCTOR_RABBITMQ_PASSWORD={rabbitmq_password}",
            "VITE_API_BASE_URL=/api/v1",
            "VITE_ENABLE_LEGACY_API=false",
            "",
        ]
    )
    TARGET.write_text(content, encoding="utf-8", newline="\n")
    print("Created ignored local .env with disposable credentials")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
