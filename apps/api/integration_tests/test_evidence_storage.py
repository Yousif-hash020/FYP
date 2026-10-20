"""Actual isolated private S3 smoke; synthetic bytes, not recorder acceptance."""

import asyncio
import json
import os
import secrets
import shutil
import subprocess
from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4

import httpx
from pydantic import SecretBytes, SecretStr

from integration_tests.evidence_fixture import IMAGE, storage_image
from neuroproctor.common.errors import ApiError
from neuroproctor.modules.evidence.sealing import EvidenceSealer
from neuroproctor.modules.evidence.storage import PrivateObjectStore


def test_actual_private_encrypted_s3_round_trip_roles_and_exact_delete() -> None:
    async def scenario() -> None:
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
            tenant, recording, segment = uuid4(), uuid4(), uuid4()
            sealer = EvidenceSealer(SecretBytes(secrets.token_bytes(32)))
            payload = b"Synthetic storage fixture; actual recording tested separately."
            encrypted, manifest, signature = sealer.seal(
                payload,
                institution_id=tenant,
                recording_id=recording,
                segment_id=segment,
                source="camera",
                media_type="video/webm",
                start_ms=0,
                end_ms=1,
                captured_at=datetime.now(UTC),
            )
            ready = False
            async with httpx.AsyncClient(timeout=2, trust_env=False) as client:
                for _ in range(120):
                    try:
                        response = await client.head(
                            endpoint + f"/{bucket}/{manifest.object_key}",
                            headers=read.headers(
                                "HEAD", manifest.object_key, b"", datetime.now(UTC)
                            ),
                        )
                        if response.status_code == 404:
                            ready = True
                            break
                    except httpx.HTTPError:
                        pass
                    await asyncio.sleep(0.5)
                assert ready, "Private S3 authenticated readiness did not pass"
                assert (
                    await client.head(endpoint + f"/{bucket}/{manifest.object_key}")
                ).status_code == 403
                await setup_store.bootstrap_bucket()
                await store.put(manifest.object_key, encrypted)
                retrieved = await read.get(manifest.object_key)
                assert retrieved == encrypted and payload not in retrieved
                assert (
                    sealer.open(
                        retrieved,
                        manifest,
                        signature,
                        institution_id=tenant,
                        recording_id=recording,
                    )
                    == payload
                )
                assert (
                    await client.get(endpoint + f"/{bucket}/{manifest.object_key}")
                ).status_code == 403
                for denied in (
                    store.get(manifest.object_key),
                    read.put(manifest.object_key, encrypted),
                ):
                    try:
                        await denied
                        raise AssertionError("Read/write storage role isolation failed")
                    except ApiError:
                        pass
                await store.delete(manifest.object_key)
                removed = await client.head(
                    endpoint + f"/{bucket}/{manifest.object_key}",
                    headers=read.headers("HEAD", manifest.object_key, b"", datetime.now(UTC)),
                )
                assert removed.status_code == 404
            (root / "artifacts/test-results/evidence-storage-smoke.json").write_text(
                json.dumps(
                    {
                        "status": "PASS",
                        "scope": "ACTUAL_PRIVATE_S3_SYNTHETIC_ENCRYPTED_BYTES_NOT_MEDIA_RECORDING",
                        "image": IMAGE,
                        "image_id": pinned_image,
                        "anonymous_denial": "PASS",
                        "role_isolation": "PASS",
                        "encrypted_round_trip": "PASS",
                        "exact_owned_object_delete": "PASS",
                    },
                    indent=2,
                )
                + "\n",
                encoding="utf-8",
            )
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

    asyncio.run(scenario())
