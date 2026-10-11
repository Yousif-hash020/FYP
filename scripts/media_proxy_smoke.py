"""Real Docker nginx/API/guard negative smoke, never mocked auth or real media."""

from __future__ import annotations

import asyncio
import json
import subprocess
from pathlib import Path
from uuid import uuid4

import httpx
from websockets.asyncio.client import connect
from websockets.exceptions import InvalidStatus

from tasks import docker_compose

ROOT = Path(__file__).resolve().parents[1]


async def main() -> None:
    checks = 0
    async with httpx.AsyncClient(
        timeout=5, trust_env=False, follow_redirects=False
    ) as client:
        for port in (8000, 5173):
            origin = f"http://127.0.0.1:{port}"
            target = f"/api/v1/media/grants/{uuid4()}"
            for suffix in ("", "/rtc/validate"):
                response = await client.get(origin + target + suffix)
                if (
                    response.status_code != 401
                    or response.json()["code"] != "AUTHENTICATION_REQUIRED"
                ):
                    raise RuntimeError(
                        "Docker media read/validation did not deny unauthenticated access"
                    )
                checks += 1
            for headers in (
                {"Origin": "http://localhost:5173"},
                {
                    "Origin": "https://other.invalid",
                    "Cookie": "np_session=synthetic-invalid",
                },
            ):
                try:
                    async with connect(
                        origin.replace("http://", "ws://") + target + "/rtc",
                        additional_headers=headers,
                        proxy=None,
                        open_timeout=5,
                        close_timeout=2,
                    ):
                        raise RuntimeError(
                            "Docker media WebSocket admitted an unauthorized peer"
                        )
                except InvalidStatus as exc:
                    if exc.response.status_code != 403:
                        raise RuntimeError(
                            "Docker media WebSocket denial had an unexpected status"
                        ) from None
                checks += 1
    probe = (
        "from pathlib import Path; import os, stat; "
        "from neuroproctor.modules.media.health import journal_healthy; "
        "p=Path('/var/lib/neuroproctor/media/cleanup.sqlite'); "
        "assert journal_healthy(p); assert os.getuid()==10001; "
        "assert stat.S_IMODE(p.stat().st_mode)==0o600; "
        "assert stat.S_IMODE(p.parent.stat().st_mode)==0o700; "
        "assert int(next(x.split(':',1)[1] for x in Path('/proc/self/status').read_text().splitlines() if x.startswith('CapEff:')),16)==0"
    )
    result = await asyncio.to_thread(
        subprocess.run,
        docker_compose(
            "--profile", "media", "exec", "-T", "media-guard", "python", "-c", probe
        ),
        capture_output=True,
        text=True,
        timeout=15,
    )
    if result.returncode:
        raise RuntimeError(
            "Docker guard readiness/private permissions/non-root/capability gate failed"
        )
    output = ROOT / "artifacts" / "test-results" / "media-proxy-smoke.json"
    output.write_text(
        json.dumps(
            {
                "scope": "LOCAL_DOCKER_NGINX_API_INDEPENDENT_GUARD_NEGATIVE_SMOKE",
                "unauthenticated_read_probe_and_websocket_checks": checks,
                "guard_fresh_private_0600_journal_0700_directory_nonroot_zero_capabilities": "PASS",
                "positive_media_evidence": "SEPARATE_ACTUAL_SFU_BROWSER_GATE",
                "production_ready": False,
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    print(
        f"Docker nginx/API denied {checks} unauthenticated/foreign-origin accesses; independent private guard ready"
    )


if __name__ == "__main__":
    asyncio.run(main())
