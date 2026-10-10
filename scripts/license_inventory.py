"""Record installed/locked package license metadata; not a legal compliance opinion."""

from __future__ import annotations

import importlib.metadata
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    python_packages = []
    for distribution in importlib.metadata.distributions():
        metadata = distribution.metadata
        classifiers = [
            item.removeprefix("License :: ")
            for item in metadata.get_all("Classifier", [])
            if item.startswith("License :: ")
        ]
        python_packages.append(
            {
                "name": metadata["Name"],
                "version": distribution.version,
                "license": metadata.get("License-Expression")
                or metadata.get("License")
                or classifiers
                or "METADATA_MISSING",
            }
        )
    lock = json.loads(
        (ROOT / "apps" / "web" / "package-lock.json").read_text(encoding="utf-8")
    )
    node_packages = [
        {
            "name": path.split("node_modules/")[-1],
            "version": package.get("version"),
            "license": package.get("license", "METADATA_MISSING"),
            "dev": package.get("dev", False),
        }
        for path, package in lock["packages"].items()
        if path
    ]
    result = {
        "python": sorted(python_packages, key=lambda item: item["name"]),
        "node": node_packages,
        "scope": "Installed API development environment and locked frontend dependencies; separate container component notices apply",
        "legal_review": "NOT_CERTIFIED",
    }
    output = ROOT / "artifacts" / "test-results" / "license-inventory.json"
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(
        f"Recorded {len(python_packages)} Python and {len(node_packages)} JavaScript license entries"
    )


if __name__ == "__main__":
    main()
