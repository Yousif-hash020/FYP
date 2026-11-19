"""Run real synthetic recorder gates against an existing migrated test DB only.

No migrations, database creation/removal, image pull, model loading or training.
The fixture removes only its own random ephemeral S3 container and browser.
"""

import argparse
import asyncio
import json
import os
import re
import subprocess
import sys
import time

import httpx
from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine

from local_database import ROOT, database_url, local_environment


async def recreate_sfu(run_id: str) -> None:
    from prepare_windows_media import prepare, virtual_interface

    name = "neuroproctor-enterprise-livekit-1"

    def inspect(field: str) -> str:
        return subprocess.check_output(
            ["docker", "inspect", "--format", "{{." + field + "}}", name],
            text=True,
            stderr=subprocess.DEVNULL,
            timeout=10,
        ).strip()

    before, image = inspect("Id"), inspect("Image")
    address = virtual_interface()
    prepare(address)
    began = time.monotonic()
    result = await asyncio.to_thread(
        subprocess.run,
        [
            "docker",
            "compose",
            "--env-file",
            ".env",
            "-f",
            "infrastructure/compose/compose.yml",
            "-f",
            "infrastructure/compose/media.yml",
            "-f",
            "infrastructure/compose/media-windows.yml",
            "--profile",
            "media",
            "up",
            "-d",
            "--no-deps",
            "--no-build",
            "--pull",
            "never",
            "--force-recreate",
            "livekit",
        ],
        cwd=ROOT,
        env={**os.environ, "NEUROPROCTOR_LOCAL_MEDIA_IP": address},
        capture_output=True,
        timeout=60,
    )
    assert result.returncode == 0, (
        "Only the existing local SFU was targeted; recreation failed"
    )
    after = inspect("Id")
    assert after != before and inspect("Image") == image
    async with (
        httpx.AsyncClient(timeout=1, trust_env=False) as client,
        asyncio.timeout(15),
    ):
        while True:
            try:
                if (await client.get("http://127.0.0.1:7880/")).status_code == 200:
                    break
            except httpx.HTTPError:
                pass
            await asyncio.sleep(0.1)
    report = {
        "service": name,
        "before_id": before,
        "after_id": after,
        "same_cached_image": image,
        "http_ready": True,
        "recreation_seconds": time.monotonic() - began,
        "database_or_volume_mutations": False,
        "downloads": False,
    }
    (
        ROOT / f"ml/reports/sprint25-real-recorder-{run_id}-service-recreation.json"
    ).write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")


async def main(database: str, run_id: str, ending: str | None, recreate: bool) -> int:
    if not re.fullmatch(r"np_authz_test_[0-9a-f]{32}", database):
        raise ValueError("Only a retained synthetic authorization database is allowed")
    if not re.fullmatch(r"[a-z0-9-]{1,48}", run_id):
        raise ValueError("Invalid evidence run identifier")
    values = local_environment()
    engine = create_async_engine(database_url(values, database), hide_parameters=True)
    try:
        async with engine.connect() as connection:
            revision = await connection.scalar(
                text("SELECT version_num FROM alembic_version")
            )
            if revision != "0026":
                raise RuntimeError(
                    "Existing migration 0026 is required; nothing was changed"
                )
    finally:
        await engine.dispose()
    environment = {
        **os.environ,
        "PYTHONPATH": os.pathsep.join(
            str(ROOT / p) for p in ("ml", "apps/api/src", "apps/api")
        ),
        "NP_TEST_REAL_RECORDING": "true",
        "NP_TEST_RECORDING_REPORT_PREFIX": "sprint25-real-recorder-" + run_id,
        "NP_TEST_NATIVE_RTC_PORT": "7880",
        "NP_TEST_LIVEKIT_KEY": values["NEUROPROCTOR_LIVEKIT_API_KEY"],
        "NP_TEST_LIVEKIT_SECRET": values["NEUROPROCTOR_LIVEKIT_API_SECRET"],
        "NP_TEST_ADMIN_DATABASE_URL": database_url(values, database),
        "NP_TEST_RUNTIME_DATABASE_URL": database_url(values, database, runtime=True),
    }
    stem = "sprint25-real-recorder-" + run_id
    log = ROOT / "artifacts/test-results" / (stem + ".log")
    xml = ROOT / "artifacts/test-results" / (stem + ".xml")
    if log.exists() or xml.exists():
        raise ValueError(
            "Run identifier already has evidence; choose a fresh identifier"
        )
    if recreate:
        await recreate_sfu(run_id)
    args = [
        sys.executable,
        "-m",
        "pytest",
        "integration_tests/test_recording_camera_end_to_end.py",
        "-s",
        "--tb=short",
        "--junitxml=" + str(xml),
    ]
    if ending:
        args.extend(["-k", ending])
    with log.open("w", encoding="utf-8") as output:
        result = await asyncio.to_thread(
            subprocess.run,
            args,
            cwd=ROOT / "apps/api",
            env=environment,
            stdout=output,
            stderr=subprocess.STDOUT,
            timeout=600,
        )
    print(
        json.dumps(
            {
                "exit_code": result.returncode,
                "log": str(log.relative_to(ROOT)),
                "xml": str(xml.relative_to(ROOT)),
                "database_preserved": True,
            }
        )
    )
    return result.returncode


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--database", required=True)
    parser.add_argument("--run-id", required=True)
    parser.add_argument(
        "--recreate-sfu",
        action="store_true",
        help="Recreate only existing local SFU using cached image; preserve DB/volumes",
    )
    parser.add_argument(
        "--ending", choices=("complete", "stop", "revoke", "disconnect_reconnect")
    )
    options = parser.parse_args()
    raise SystemExit(
        asyncio.run(
            main(options.database, options.run_id, options.ending, options.recreate_sfu)
        )
    )
