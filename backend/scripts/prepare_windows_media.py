"""Prepare the local Docker NAT addresses; no credentials in generated config.

Only the WSL virtual-interface IPv4 address is used. Signaling stays on loopback;
media also binds that private interface so native Windows sockets can reach it.
No firewall edits, downloads, DB recreation, volume deletion or schema downgrade.
"""

import argparse
import ipaddress
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def virtual_interface() -> str:
    result = subprocess.run(
        [
            "powershell",
            "-NoProfile",
            "-Command",
            "Get-NetIPAddress -AddressFamily IPv4 | "
            "Where-Object InterfaceAlias -Like 'vEthernet (WSL*' | "
            "Select-Object -ExpandProperty IPAddress",
        ],
        capture_output=True,
        text=True,
        check=True,
        timeout=10,
    )
    addresses = result.stdout.strip().splitlines()
    if len(addresses) != 1:
        raise ValueError("Exactly one WSL virtual-interface IPv4 address required")
    address = ipaddress.ip_address(addresses[0].strip())
    if (
        address.version != 4
        or not address.is_private
        or address.is_loopback
        or address.is_link_local
        or address.is_unspecified
        or address.is_multicast
    ):
        raise ValueError("Private WSL virtual-interface address required")
    return str(address)


def prepare(address: str) -> Path:
    # Replace exact reviewed fields once; fail if the base configuration changed.
    template = (ROOT / "infrastructure/media/livekit/development.yaml").read_text()
    changes = {
        "node_ip: 127.0.0.1": f"node_ip: {address}",
        "domain: localhost": f"domain: {address}",
        'allow_restricted_peer_cidrs: ["127.0.0.0/8"]': f'allow_restricted_peer_cidrs: ["127.0.0.0/8", "{address}/32"]',
    }
    if "enable_loopback_candidate: false" not in template:
        raise ValueError("Docker NAT must not gather duplicate loopback candidates")
    for before, after in changes.items():
        if template.count(before) != 1:
            raise ValueError("Base media configuration changed; review required")
        template = template.replace(before, after)
    target = ROOT / "artifacts/media/livekit-windows.yaml"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(template, encoding="utf-8")
    return target


def main(start: bool) -> None:
    import os

    address = virtual_interface()
    target = prepare(address)
    print(
        f"Local Windows media config: {target.relative_to(ROOT)}; private ICE address {address}"
    )
    if start:
        subprocess.run(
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
                "infra",
                "--profile",
                "media",
                "--profile",
                "identity",
                "up",
                "-d",
                "--no-build",
                "--pull",
                "never",
                "postgres",
                "redis",
                "keycloak",
                "livekit",
            ],
            cwd=ROOT,
            env={**os.environ, "NEUROPROCTOR_LOCAL_MEDIA_IP": address},
            check=True,
        )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--start", action="store_true")
    main(parser.parse_args().start)
