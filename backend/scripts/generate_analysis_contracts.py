"""Export the independent AI v1 JSON schemas without creating a runtime or principal."""

import argparse
import json
from pathlib import Path

from pydantic import TypeAdapter

from neuroproctor.modules.analysis.contracts import (
    AnalysisRequest,
    ModelManifest,
    NotAnalyzed,
)
from neuroproctor.modules.analysis.quarantine import QuarantinedBundle
from neuroproctor.modules.analysis.registry_contracts import (
    ActiveModel,
    DeploymentCommand,
    EvaluationPolicy,
    GateRecord,
    GovernanceCommand,
    GovernanceRecord,
    ModelRecord,
    RegisterModel,
    SubmitReport,
)

ROOT = Path(__file__).resolve().parents[1]
SPEC = ROOT / "packages" / "contracts" / "analysis.v1.schema.json"


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    schema = TypeAdapter(
        AnalysisRequest
        | NotAnalyzed
        | ModelManifest
        | QuarantinedBundle
        | RegisterModel
        | ModelRecord
        | EvaluationPolicy
        | GateRecord
        | SubmitReport
        | GovernanceCommand
        | GovernanceRecord
        | DeploymentCommand
        | ActiveModel
    ).json_schema()
    schema["$schema"] = "https://json-schema.org/draft/2020-12/schema"
    schema["title"] = "NeuroProctor private AI v1 contracts"
    content = json.dumps(schema, indent=2) + "\n"
    if args.check:
        if not SPEC.is_file() or SPEC.read_text(encoding="utf-8") != content:
            raise RuntimeError("Private AI schema drift; regenerate and review")
        print("Private AI v1 schemas match source")
    else:
        SPEC.write_text(content, encoding="utf-8", newline="\n")
        print("Generated private AI v1 schemas; no model or service was started")


if __name__ == "__main__":
    main()
