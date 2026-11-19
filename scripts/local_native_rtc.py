"""Bounded local Windows RTC fixture using an existing cached SFU image.

Use the isolated monitoring Python. No downloads, firewall edits, physical-LAN
binding, webcam, microphone or production rollout. Docker NAT must gather only
the real network interface, not a competing loopback-backed candidate mapped
to the same advertised endpoint. Windows native sockets need the private WSL
interface mapping instead of the browser-only loopback mapping.
An ephemeral SFU advertises the host's private WSL virtual-interface address;
signaling stays on loopback. All container/config resources created here are
removed on completion; existing compose services and volumes are preserved.
"""

import argparse
import ipaddress
import os
import subprocess
import sys
import tempfile
import json
from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4

import yaml

from local_database import ROOT, local_environment

IMAGE = "neuroproctor-enterprise-livekit:development"


def private_interface() -> str:
    result = subprocess.run(
        [
            "powershell",
            "-NoProfile",
            "-Command",
            "Get-NetIPAddress -AddressFamily IPv4 | "
            "Where-Object InterfaceAlias -Like 'vEthernet (WSL*' | "
            "Select-Object -ExpandProperty IPAddress",
        ],
        check=True,
        capture_output=True,
        text=True,
        timeout=10,
    )
    addresses = result.stdout.strip().splitlines()
    if len(addresses) != 1:
        raise ValueError(
            "Exactly one local WSL virtual-interface IPv4 address required"
        )
    address = ipaddress.ip_address(addresses[0].strip())
    if (
        address.version != 4
        or not address.is_private
        or address.is_loopback
        or address.is_link_local
        or address.is_unspecified
        or address.is_multicast
    ):
        raise ValueError("A private WSL virtual-interface IPv4 address is required")
    return str(address)


def main(database: bool, port: int = 17880) -> int:
    if not 1024 <= port <= 65533:
        raise ValueError("Fixture requires three unprivileged ports")
    values = local_environment()  # Refuses deployed environments; never prints keys.
    interface = private_interface()
    subprocess.run(
        ["docker", "image", "inspect", "--format", "{{.Id}}", IMAGE],
        check=True,
        stdout=subprocess.DEVNULL,
        timeout=10,
    )
    staging = (
        ROOT / ".local_ai_staging/sania_surveillance/temporary_outputs"
    ).resolve()
    if not staging.is_relative_to(ROOT.resolve()) or any(
        p.is_symlink() for p in staging.parents
    ):
        raise ValueError("Fixture staging must stay within the existing workspace")
    staging.mkdir(parents=True, exist_ok=True)
    name = "np-native-camera-" + uuid4().hex
    report = (
        ROOT
        / "ml/reports/rtc-runs"
        / (datetime.now(UTC).strftime("%Y%m%dT%H%M%S%fZ") + "-" + name + ".json")
    )
    report.parent.mkdir(parents=True, exist_ok=True)
    started = False
    with tempfile.TemporaryDirectory(prefix="sfu-", dir=staging) as temporary:
        config = yaml.safe_load(
            (ROOT / "infrastructure/media/livekit/development.yaml").read_text()
        )
        config["port"] = port
        config["rtc"].update(node_ip=interface, tcp_port=port + 1, udp_port=port + 2)
        config["turn"]["enabled"] = False
        path = Path(temporary) / "private.yaml"
        path.write_text(yaml.safe_dump(config), encoding="utf-8")
        environment = {
            **os.environ,
            "LIVEKIT_KEYS": values["NEUROPROCTOR_LIVEKIT_API_KEY"]
            + ": "
            + values["NEUROPROCTOR_LIVEKIT_API_SECRET"],
            "PYTHONPATH": os.pathsep.join(
                str(ROOT / p) for p in ("ml", "apps/api/src", "apps/api")
            ),
            "NP_TEST_NATIVE_RTC_PORT": str(port),
        }
        try:
            subprocess.run(
                [
                    "docker",
                    "run",
                    "-d",
                    "--pull",
                    "never",
                    "--name",
                    name,
                    "--label",
                    "neuroproctor.fixture=native-camera",
                    "--read-only",
                    "--memory",
                    "256m",
                    "--cpus",
                    "2",
                    "--cap-drop",
                    "ALL",
                    "--security-opt",
                    "no-new-privileges:true",
                    "-e",
                    "LIVEKIT_KEYS",
                    "-e",
                    "GOMAXPROCS=2",
                    "-p",
                    f"127.0.0.1:{port}:{port}",
                    "-p",
                    f"{interface}:{port + 1}:{port + 1}",
                    "-p",
                    f"{interface}:{port + 2}:{port + 2}/udp",
                    "--mount",
                    f"type=bind,source={path},target=/etc/livekit/private.yaml,readonly",
                    IMAGE,
                    "--config",
                    "/etc/livekit/private.yaml",
                ],
                env=environment,
                check=True,
                stdout=subprocess.DEVNULL,
                timeout=20,
            )
            started = True
            # RoomControl's bounded retry-free health request fails closed if SFU
            # startup is unavailable; no fallback to another room or public URL.
            command = [
                sys.executable,
                "-m",
                "monitoring.livekit_probe",
                "--port",
                str(port),
                "--output",
                str(report),
            ]
            result = subprocess.run(command, cwd=ROOT, env=environment, timeout=40)
            if result.returncode and not report.exists():
                report.write_text(
                    json.dumps(
                        {
                            "status": "NATIVE_RTC_PROBE_FAILED",
                            "returncode": result.returncode,
                            "models_enabled": False,
                            "complete_application_end_to_end_passed": False,
                        },
                        indent=2,
                    )
                    + "\n",
                    encoding="utf-8",
                )
            print(f"Native RTC fixture report: {report.relative_to(ROOT)}", flush=True)
            if result.returncode or not database:
                return result.returncode
            return subprocess.run(
                [
                    sys.executable,
                    "scripts/authorization_integration.py",
                    "--mode",
                    "camera-worker",
                    "--preserve",
                ],
                cwd=ROOT,
                env=environment,
                timeout=180,
            ).returncode
        finally:
            # Exact newly generated container name only; never compose down/prune.
            # Docker may have created a stopped container before returning failure.
            if (
                started
                or subprocess.run(
                    ["docker", "container", "inspect", name],
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    timeout=10,
                ).returncode
                == 0
            ):
                subprocess.run(
                    ["docker", "rm", "-f", name],
                    check=True,
                    stdout=subprocess.DEVNULL,
                    timeout=20,
                )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--database", action="store_true", help="Also run protected PostgreSQL case"
    )
    parser.add_argument("--port", type=int, default=17880)
    args = parser.parse_args()
    raise SystemExit(main(args.database, args.port))
