"""Real local Keycloak/browser gate; creates and removes synthetic users only."""

from __future__ import annotations

import os
import secrets
import shutil
import subprocess
import sys
import uuid
from pathlib import Path

import httpx
from dotenv import dotenv_values

ROOT = Path(__file__).resolve().parents[1]


def require_success(response: httpx.Response) -> None:
    if response.status_code >= 400:
        raise RuntimeError(
            f"Local identity fixture operation failed: HTTP {response.status_code}"
        )


def main() -> int:
    values = dotenv_values(ROOT / ".env")
    username = f"synthetic-{uuid.uuid4().hex}"
    password = secrets.token_urlsafe(32)
    with httpx.Client(
        base_url="http://127.0.0.1:8081", timeout=15, trust_env=False
    ) as client:
        response = client.post(
            "/realms/master/protocol/openid-connect/token",
            data={
                "grant_type": "password",
                "client_id": "admin-cli",
                "username": values["NEUROPROCTOR_KEYCLOAK_ADMIN"],
                "password": values["NEUROPROCTOR_KEYCLOAK_ADMIN_PASSWORD"],
            },
        )
        require_success(response)
        client.headers["Authorization"] = f"Bearer {response.json()['access_token']}"
        created = client.post(
            "/admin/realms/neuroproctor/users",
            json={
                "username": username,
                "enabled": True,
                "firstName": "Synthetic",
                "lastName": "Integration",
                "email": "synthetic@example.invalid",
                "emailVerified": True,
                "credentials": [
                    {"type": "password", "value": password, "temporary": False}
                ],
            },
        )
        require_success(created)
        user_id = created.headers["location"].rsplit("/", 1)[1]
        try:
            executable = shutil.which("npm")
            if executable is None:
                raise RuntimeError("npm is unavailable")
            environment = os.environ.copy()
            environment["NP_SYNTHETIC_USERNAME"] = username
            environment["NP_SYNTHETIC_PASSWORD"] = password
            result = subprocess.run(
                [
                    executable,
                    "exec",
                    "--",
                    "playwright",
                    "test",
                    "-c",
                    "playwright.identity.config.ts",
                ],
                cwd=ROOT / "apps" / "web",
                env=environment,
                check=False,
            )
            return result.returncode
        finally:
            deleted = client.delete(f"/admin/realms/neuroproctor/users/{user_id}")
            require_success(deleted)
            print(
                "Removed synthetic identity fixture; credentials were never persisted"
            )


if __name__ == "__main__":
    sys.exit(main())
