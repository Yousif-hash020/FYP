"""Export OpenAPI and reproducible TypeScript schemas; --check refuses drift."""

from __future__ import annotations

import argparse
import json
import shutil
import subprocess
from pathlib import Path

from neuroproctor.common.config import Settings
from neuroproctor.main import create_app

ROOT = Path(__file__).resolve().parents[1]
SPEC = ROOT / "packages" / "contracts" / "api.openapi.json"
TYPES = ROOT.parent / "frontend" / "src" / "services" / "generated" / "api.d.ts"


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    content = (
        json.dumps(
            create_app(
                Settings(
                    _env_file=None,
                    environment="test",
                    oidc_issuer=None,
                    authorization_database_url=None,
                )
            ).openapi(),
            indent=2,
        )
        + "\n"
    )
    generated = ROOT / "artifacts" / "contracts"
    generated.mkdir(parents=True, exist_ok=True)
    candidate_spec = generated / "api.openapi.json"
    candidate_types = generated / "api.d.ts"
    candidate_spec.write_text(content, encoding="utf-8", newline="\n")
    npm = shutil.which("npm")
    if npm is None:
        raise RuntimeError("npm is required for contract generation")
    for command in (
        [
            npm,
            "exec",
            "--",
            "openapi-typescript",
            str(candidate_spec),
            "--output",
            str(candidate_types),
        ],
        [npm, "exec", "--", "prettier", "--write", str(candidate_types)],
    ):
        subprocess.run(command, cwd=ROOT.parent / "frontend", check=True)
    types_content = candidate_types.read_text(encoding="utf-8")
    if args.check:
        if not SPEC.exists() or SPEC.read_text(encoding="utf-8") != content:
            raise RuntimeError("OpenAPI contract drift; regenerate and review")
        if not TYPES.exists() or TYPES.read_text(encoding="utf-8") != types_content:
            raise RuntimeError("TypeScript contract drift; regenerate and review")
        print("OpenAPI and generated TypeScript contracts match the application")
    else:
        SPEC.parent.mkdir(parents=True, exist_ok=True)
        TYPES.parent.mkdir(parents=True, exist_ok=True)
        SPEC.write_text(content, encoding="utf-8", newline="\n")
        TYPES.write_text(types_content, encoding="utf-8", newline="\n")
        print("Generated OpenAPI and TypeScript schemas")


if __name__ == "__main__":
    main()
