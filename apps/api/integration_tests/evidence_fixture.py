"""Owned isolated actual S3 fixture shared by storage and recorder integration."""

import asyncio
import json
import os
import secrets
import shutil
import subprocess
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4

import httpx
from pydantic import SecretStr

from neuroproctor.modules.evidence.storage import PrivateObjectStore

IMAGE = "neuroproctor-enterprise-seaweedfs:4.48-security1"


async def storage_image(docker: str) -> str:
    raw = await asyncio.to_thread(
        subprocess.check_output,
        [docker, "image", "inspect", IMAGE, "--format", "{{json .}}"],
        text=True,
    )
    metadata = json.loads(raw)
    labels = metadata.get("Config", {}).get("Labels", {})
    if (
        labels.get("org.opencontainers.image.revision")
        != "530be3e37337488ecc34d58441e0bc476e121c93"
        or labels.get("org.opencontainers.image.version") != "4.48-security1"
    ):
        raise RuntimeError("Private storage image is not the reviewed local security build")
    identifier = metadata["Id"]
    root = Path(__file__).resolve().parents[3]
    (root / "artifacts/test-results/seaweedfs-runtime-image.json").write_text(
        json.dumps(
            {
                "tag": IMAGE,
                "image_id": identifier,
                "labels": labels,
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    return str(identifier)


@asynccontextmanager
async def private_storage() -> AsyncIterator[tuple[PrivateObjectStore, PrivateObjectStore]]:
    docker = shutil.which("docker")
    assert docker is not None
    pinned_image = await storage_image(docker)
    root = Path(__file__).resolve().parents[3]
    fixture_dir = root / "artifacts" / "recovery" / "private-storage-fixtures" / uuid4().hex
    fixture_dir.mkdir(parents=True)
    config = fixture_dir / "identities.json"
    bucket = "np-test-" + uuid4().hex
    writer, reader = "npwriter" + secrets.token_hex(8), "npreader" + secrets.token_hex(8)
    writer_secret, reader_secret = secrets.token_urlsafe(32), secrets.token_urlsafe(32)
    setup, setup_secret = "npsetup" + secrets.token_hex(8), secrets.token_urlsafe(32)
    account = {"id": "np-test-owner", "displayName": "Synthetic evidence owner"}
    config.write_text(
        json.dumps(
            {
                "identities": [
                    {
                        "name": "setup",
                        "account": account,
                        "credentials": [{"accessKey": setup, "secretKey": setup_secret}],
                        "actions": ["Admin"],
                    },
                    {
                        "name": "writer",
                        "account": account,
                        "credentials": [{"accessKey": writer, "secretKey": writer_secret}],
                        "actions": ["Write:" + bucket],
                    },
                    {
                        "name": "reader",
                        "account": account,
                        "credentials": [{"accessKey": reader, "secretKey": reader_secret}],
                        "actions": ["Read:" + bucket],
                    },
                ]
            }
        ),
        encoding="utf-8",
    )
    name = "np-storage-test-" + uuid4().hex
    created = False
    stores: list[PrivateObjectStore] = []
    try:
        result = await asyncio.to_thread(
            subprocess.run,
            [
                docker,
                "run",
                "-d",
                "--name",
                name,
                "--label",
                "neuroproctor.scope=synthetic-storage-test",
                "--user",
                "65532:65532",
                "--read-only",
                "--cap-drop=ALL",
                "--security-opt",
                "no-new-privileges:true",
                "--memory",
                "384m",
                "--cpus",
                "1",
                "--tmpfs",
                "/data:rw,uid=65532,gid=65532,size=268435456",
                "--tmpfs",
                "/tmp:rw,uid=65532,gid=65532,size=67108864",  # noqa: S108 - private container tmpfs
                "-p",
                "127.0.0.1::8333",
                "-e",
                "AWS_ACCESS_KEY_ID",
                "-e",
                "AWS_SECRET_ACCESS_KEY",
                "--mount",
                f"type=bind,source={config},target=/run/identities.json,readonly",
                pinned_image,
                "mini",
                "-dir=/data",
                "-s3.config=/run/identities.json",
                "-ip=127.0.0.1",
                "-ip.bind=0.0.0.0",
                "-admin.ui=false",
                "-webdav=false",
                "-s3.port.iceberg=0",
                "-s3.port.lance=0",
                "-volume.max=1",
                "-master.volumeSizeLimitMB=64",
                "-master.telemetry=false",
                "-filer.disableDirListing",
                "-filer.exposeDirectoryData=false",
                "-s3.allowDeleteBucketNotEmpty=false",
                "-s3.readerCacheSizeMB=32",
            ],
            capture_output=True,
            env={
                **os.environ,
                "AWS_ACCESS_KEY_ID": setup,
                "AWS_SECRET_ACCESS_KEY": setup_secret,
            },
            timeout=30,
        )
        assert result.returncode == 0, "Private storage fixture could not start"
        created = True
        port = await asyncio.to_thread(
            subprocess.check_output, [docker, "port", name, "8333/tcp"], text=True
        )
        assert port.strip().startswith("127.0.0.1:")
        endpoint = "http://" + port.strip()
        store = PrivateObjectStore(
            endpoint, bucket, writer, SecretStr(writer_secret), development=True
        )
        read = PrivateObjectStore(
            endpoint, bucket, reader, SecretStr(reader_secret), development=True
        )
        stores.extend((store, read))
        setup_store = PrivateObjectStore(
            endpoint, bucket, setup, SecretStr(setup_secret), development=True
        )
        stores.append(setup_store)
        key = f"{uuid4().hex}/{uuid4().hex}/{uuid4().hex}.enc"
        async with httpx.AsyncClient(timeout=2, trust_env=False) as client:
            for _ in range(120):
                try:
                    response = await client.head(
                        endpoint + f"/{bucket}/{key}",
                        headers=read.headers("HEAD", key, b"", datetime.now(UTC)),
                    )
                    if response.status_code == 404:
                        break
                except httpx.HTTPError:
                    pass
                await asyncio.sleep(0.5)
            else:
                raise AssertionError("Actual private S3 did not become ready")
        await setup_store.bootstrap_bucket()
        yield store, read
    finally:
        for store in stores:
            await store.close()
        if created:
            # Exact randomly named container created by this test; no volumes
            # or application services are enumerated or removed.
            await asyncio.to_thread(
                subprocess.run, [docker, "rm", "-f", name], capture_output=True, timeout=20
            )
        config.unlink(missing_ok=True)
        fixture_dir.rmdir()
