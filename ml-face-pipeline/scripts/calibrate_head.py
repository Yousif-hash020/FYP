"""Development-only direction thresholds; never changes geometric angle estimates."""

import itertools
import json

from bootstrap import ROOT

from neuroproctor_face.evaluation import directional_metrics
from neuroproctor_face.geometry import PoseConfig, PoseState


def main():
    folder = ROOT / "reports/independent-v1"
    output = folder / "head-threshold-choice.json"
    if output.exists() or (folder / "head-holdout.json").exists():
        raise ValueError("Do not overwrite thresholds or tune after holdout")
    source = json.loads((folder / "head-development.json").read_text())
    rows = source["records"]
    classes = ["FORWARD", "LEFT", "RIGHT", "UP", "DOWN", "TILTED", "UNKNOWN"]
    candidates = []
    for yaw, pitch, roll in itertools.product(
        [10.0, 15.0, 20.0, 25.0, 30.0], [3.0, 5.0, 8.0, 10.0, 15.0], [20.0, 30.0, 45.0]
    ):
        state = PoseState(PoseConfig(yaw_threshold=yaw, pitch_threshold=pitch, roll_threshold=roll))
        metrics = directional_metrics(
            [r["reference_direction"] for r in rows],
            [state.direction(r["relative_angles"]) for r in rows],
            classes,
        )
        candidates.append(
            ({"yaw_threshold": yaw, "pitch_threshold": pitch, "roll_threshold": roll}, metrics)
        )
    chosen, metrics = max(candidates, key=lambda item: item[1]["macro_f1_supported_classes"])
    result = {
        "configuration": chosen,
        "development_metrics": metrics,
        "development_subjects": source["subjects"],
        "candidates": len(candidates),
        "selection": "Maximum development macro F1, tie uses fixed grid order",
        "original_development_macro_f1": source["direction_metrics"]["macro_f1_supported_classes"],
        "geometric_angle_estimates_changed": False,
        "application_defaults_changed": False,
        "production_accepted": False,
    }
    output.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result), flush=True)


if __name__ == "__main__":
    main()
