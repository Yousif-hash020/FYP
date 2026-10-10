"""Capture only measured successful sprint evidence and hashes of local artifacts."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import shutil
import subprocess
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "artifacts" / "test-results"


def load_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def junit_counts(path: Path) -> dict[str, int]:
    # Read only attributes of locally generated JUnit suites. No XML entities
    # or document instructions are interpreted by this metadata extractor.
    suites = re.findall(r"<testsuite\b([^>]*)>", path.read_text(encoding="utf-8"))
    totals = {name: 0 for name in ("tests", "failures", "errors", "skipped")}
    if not suites:
        raise RuntimeError(f"No measured test suites in {path.name}")
    for suite in suites:
        for name in totals:
            value = re.search(rf'\b{name}="(\d+)"', suite)
            totals[name] += int(value[1]) if value else 0
    if totals["failures"] or totals["errors"] or not totals["tests"]:
        raise RuntimeError(f"Test gate is not successful: {path.name}")
    return totals


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--sprint", required=True, choices=[f"{value:02}" for value in range(1, 26)]
    )
    args = parser.parse_args()
    verifier = load_json(RESULTS / "verify-sprint.json")
    if verifier.get("status") != "PASS" or verifier.get("sprint") != args.sprint:
        raise RuntimeError("Requested sprint has no completed successful verifier")
    revision = verifier["commit_sha"]
    current_revision = subprocess.run(
        ["git", "rev-parse", "HEAD"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=True,
    ).stdout.strip()
    if current_revision != revision:
        raise RuntimeError(
            "Capture requires the exact verified implementation revision"
        )
    archive = ROOT / "artifacts" / "evidence" / f"SPRINT_{args.sprint}" / revision
    archive.mkdir(parents=True, exist_ok=True)

    def preserve(path: Path) -> str:
        destination = archive / path.name
        if destination.exists() and digest(destination) != digest(path):
            raise RuntimeError(
                "Refusing to overwrite different archived sprint evidence"
            )
        if not destination.exists():
            shutil.copy2(path, destination)
        return str(destination.relative_to(ROOT))

    commands = [
        json.loads(line)
        for line in (RESULTS / "commands.jsonl")
        .read_text(encoding="utf-8")
        .splitlines()
    ]
    commands = [item for item in commands if item["commit_sha"] == revision]
    if not commands or any(item["exit_code"] for item in commands):
        raise RuntimeError(
            "Revision command evidence is missing or contains failed gates"
        )
    for item in commands:
        item["output_sha256"] = digest(ROOT / item["output_artifact"])
        item["archived_artifact"] = preserve(ROOT / item["output_artifact"])
    test_names = [
        "api-pytest.xml",
        "web-vitest.xml",
        "web-playwright.xml",
        "identity-playwright.xml",
        "api-health-contract.xml",
        "api-identity-contract.xml",
    ]
    if int(args.sprint) >= 3:
        test_names.extend(
            ["api-authorization-contract.xml", "api-authorization-integration.xml"]
        )
    if int(args.sprint) >= 4:
        test_names.extend(["api-directory-contract.xml", "directory-playwright.xml"])
    if int(args.sprint) >= 5:
        test_names.extend(["api-exams-contract.xml", "exams-playwright.xml"])
    if int(args.sprint) >= 6:
        test_names.extend(["api-attempts-contract.xml", "attempts-playwright.xml"])
    if int(args.sprint) >= 7:
        test_names.extend(["api-media-contract.xml", "media-playwright.xml"])
    tests = {name: junit_counts(RESULTS / name) for name in test_names}
    test_artifacts = {
        name: {
            "sha256": digest(RESULTS / name),
            "archived_artifact": preserve(RESULTS / name),
        }
        for name in test_names
    }
    images = {}
    for name in (
        "api",
        "web",
        "web-build",
        "keycloak",
        "redis",
        "postgres",
        "rabbitmq",
        *(["livekit", "livekit-build"] if int(args.sprint) >= 7 else []),
    ):
        path = RESULTS / f"{name}-trivy.json"
        report = load_json(path)
        findings = [
            finding
            for result in report.get("Results", [])
            for finding in result.get("Vulnerabilities", []) or []
        ]
        if findings:
            raise RuntimeError(f"Image vulnerability gate failed: {name}")
        images[name] = {
            "image_id": report["Metadata"]["ImageID"],
            "critical_high_findings": 0,
            "report": str(path.relative_to(ROOT)),
            "sha256": digest(path),
            "archived_artifact": preserve(path),
        }
    iac = {}
    for name in ("infrastructure", "api", "web"):
        path = RESULTS / f"{name}-iac-trivy.json"
        report = load_json(path)
        failures = [
            finding
            for result in report.get("Results", [])
            for finding in result.get("Misconfigurations", []) or []
            if finding.get("Status") == "FAIL"
        ]
        if failures:
            raise RuntimeError(f"IaC security gate failed: {name}")
        iac[name] = {
            "report": str(path.relative_to(ROOT)),
            "sha256": digest(path),
            "critical_high_failures": 0,
            "archived_artifact": preserve(path),
        }
    result = {
        "sprint": args.sprint,
        "captured_at": datetime.now(UTC).isoformat(),
        "verifier": verifier,
        "environment": {
            "os": "Windows/PowerShell",
            "ram_gb": 16,
            "dedicated_gpu": False,
            "local_node": "24.12.0",
            "container_node": "24.21.0",
            "python": "3.12.14",
            "docker_engine": "29.8.1",
            "compose": "5.5.1",
            "trivy": "0.75.0",
        },
        "tests": tests,
        "test_artifacts": test_artifacts,
        "images": images,
        "iac": iac,
        "resilience": load_json(RESULTS / "identity-resilience.json"),
        "authorization_resilience": load_json(RESULTS / "authorization-resilience.json")
        if int(args.sprint) >= 3
        else None,
        "directory_resilience": load_json(RESULTS / "directory-resilience.json")
        if int(args.sprint) >= 4
        else None,
        "commands": commands,
        "exams_resilience": load_json(RESULTS / "exams-resilience.json")
        if int(args.sprint) >= 5
        else None,
        "attempts_resilience": load_json(RESULTS / "attempts-resilience.json")
        if int(args.sprint) >= 6
        else None,
        "media_measurement": load_json(RESULTS / "media-measurement.json")
        if int(args.sprint) >= 7
        else None,
        "license_inventory_sha256": digest(RESULTS / "license-inventory.json"),
        "license_inventory_archive": preserve(RESULTS / "license-inventory.json"),
        "measurement_artifacts": {
            name: {
                "sha256": digest(RESULTS / name),
                "archived_artifact": preserve(RESULTS / name),
            }
            for name in ["identity-resilience.json"]
            + (["authorization-resilience.json"] if int(args.sprint) >= 3 else [])
            + (
                ["directory-resilience.json", "directory-import-measurement.json"]
                if int(args.sprint) >= 4
                else []
            )
            + (["exams-resilience.json"] if int(args.sprint) >= 5 else [])
            + (["attempts-resilience.json"] if int(args.sprint) >= 6 else [])
            + (
                [
                    "media-measurement.json",
                    "media-resource-measurement.json",
                    "media-proxy-smoke.json",
                ]
                if int(args.sprint) >= 7
                else []
            )
        },
        "vulnerability_database": load_json(
            ROOT / "artifacts" / "trivy-cache" / "db" / "metadata.json"
        ),
        "production_ready": False,
        "external_models": "NO_WEIGHTS_IMPORTED_OR_TRAINED",
    }
    output = ROOT / "docs" / "progress" / "evidence" / f"SPRINT_{args.sprint}.json"
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(
        f"Captured {len(commands)} successful command records with artifact hashes for {revision}"
    )


if __name__ == "__main__":
    main()
