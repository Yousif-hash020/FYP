"""Constant-bias cross-person development check, never fits final labels."""

import numpy as np
from evaluate_normalized_gaze import measured
from optimization2 import OUT, read, save


def main():
    source = read(OUT / "gaze-development.json")
    fit = source["selected_geometry"]
    rows = source["results"][fit]["records"]
    folds, pooled = [], []
    for held in ["p02", "p03"]:
        train = [r for r in rows if r["subject"] != held and r["camera_angles"] is not None]
        bias = np.median([np.array(r["camera_angles"]) - r["truth_angles"] for r in train], axis=0)
        test = [r for r in rows if r["subject"] == held]
        adjusted = [
            {
                **r,
                "adjusted_angles": None
                if r["camera_angles"] is None
                else (np.array(r["camera_angles"]) - bias).tolist(),
            }
            for r in test
        ]
        before, after = measured(test, "camera_angles"), measured(adjusted, "adjusted_angles")
        folds.append(
            {
                "held_out_development_subject": held,
                "training_offset_yaw_pitch": bias.tolist(),
                "before": before,
                "after": after,
            }
        )
        pooled.extend(adjusted)
    bias = np.median(
        [
            np.array(r["camera_angles"]) - r["truth_angles"]
            for r in rows
            if r["camera_angles"] is not None
        ],
        axis=0,
    )
    metric = measured(pooled, "adjusted_angles")
    improves_both = all(
        r["after"]["macro_f1_supported_classes"] > r["before"]["macro_f1_supported_classes"]
        for r in folds
    )
    save(
        "gaze-bias-development.json",
        {
            "fit_frozen": fit,
            "method": (
                "Median constant yaw/pitch error fitted on the other development identity; "
                "no scale, axis or directional threshold selection"
            ),
            "folds": folds,
            "pooled_out_of_person_metrics": metric,
            "improves_both_development_identities": improves_both,
            "full_development_offset_for_future_only": bias.tolist(),
            "final_data_opened": False,
            "requires_fresh_final_before_acceptance": True,
            "application_enabled": False,
        },
    )
    print(
        {
            "LOPO_F1": metric["macro_f1_supported_classes"],
            "folds": [
                (
                    r["held_out_development_subject"],
                    r["before"]["macro_f1_supported_classes"],
                    r["after"]["macro_f1_supported_classes"],
                )
                for r in folds
            ],
            "improves_both": improves_both,
            "full_development_bias": bias.tolist(),
        },
        flush=True,
    )


if __name__ == "__main__":
    main()
