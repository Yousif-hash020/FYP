"""Freeze admission and precision requirements before any new final inference."""

import math

import numpy as np
from qualification4 import checkpoint, save


def head_precision(identities, rho, repetitions=1000):
    """Planning-only beta-binomial identity effect; never observed model accuracy."""
    rng = np.random.default_rng(20261101)
    mean = 0.86
    concentration = 1 / rho - 1
    scores = []
    for _ in range(repetitions):
        p = rng.beta(mean * concentration, (1 - mean) * concentration, identities)
        # Six balanced classes, three separate episodes/class/person.
        matrix = np.zeros((6, 6), int)
        for c in range(6):
            hits = rng.binomial(3, p)
            matrix[c, c] = hits.sum()
            for failed in 3 - hits:
                destinations = [i for i in range(6) if i != c]
                matrix[c, destinations] += rng.multinomial(int(failed), [0.2] * 5)
        tp = np.diag(matrix)
        scores.append(float(np.mean(2 * tp / (matrix.sum(0) + matrix.sum(1)))))
    lo, hi = np.quantile(scores, [0.025, 0.975])
    return {
        "identities": identities,
        "assumed_identity_ICC": rho,
        "sampling_macro_F1_95_range": [float(lo), float(hi)],
        "sampling_half_width": float((hi - lo) / 2),
    }


def main():
    save(
        "head-qualification-preregistration.json",
        {
            "status": "FROZEN_BEFORE_NEW_FINAL_DATA",
            "model": "Unchanged6DRepNet300WLP/AFLW2000 deployment checkpoint",
            "sha256": "9bdcd0e072df0d21e92288b40ea1d1b3cf7173c44728ab9c45c4d673f361e018",
            "detector": "SCRFD640/.3, whole frame, exactlyone face; failures stay UNKNOWN",
            "profile": {
                "margin": 0.15,
                "axis_signs": [-1, 1, 1],
                "yaw": 20,
                "pitch": 10,
                "roll": 20,
            },
            "truth": (
                "Independent measured rotation; publisher camera convention audited before"
                " inference; relative reference subtraction as pass03; GT "
                "yaw20/pitch15/roll20, yaw-pitch-roll priority unchanged"
            ),
            "minimum_new_qualification_identities": 100,
            "development": (
                "Entirely separate identities from qualification and all20 opened "
                "BIWI/all15 opened Pointing people"
            ),
            "minimum_episodes_per_class": 300,
            "minimum_identities_per_class": 100,
            "classes": ["FORWARD", "LEFT", "RIGHT", "UP", "DOWN", "TILTED"],
            "tilt": (
                "Include both roll signs with yaw/pitch inside neutral limits, "
                "independently measured; do not generate qualification truth with model "
                "predictions"
            ),
            "design": (
                "Three separated episodes perclass/person, at least3 seconds/episode plus "
                "independent neutral segment; two sessions and varied camera/lighting/skin"
                " tones/glasses/occlusion without outcome-based exclusion"
            ),
            "video": (
                "Score all frames and episode summaries; report reference calibration "
                "failures, false direction changes/minute during measured stable episodes,"
                " jitter, latency, availability and recovery. All failures retained. No "
                "stability success without labeled stability truth"
            ),
            "UNKNOWN": (
                "Additional independently adjudicated unobservable/invalid captures from "
                "at least30 IDs; report abstention error and known-direction coverage "
                "separately"
            ),
            "statistics": (
                "2000 canonical-person cluster bootstrap, fixed six-class macroF1; "
                "session/episode dependence retained. Perclass and perID "
                "precision/recall/confusion. Never drop a supported class with zero "
                "predictions"
            ),
            "research_statistical_qualification": {
                "macro_F1_min": 0.8,
                "identity_cluster_CI95_lower_min": 0.8,
                "CI95_half_width_max": 0.05,
                "representativeness_required": True,
            },
            "qualification_is_not_exam_deployment_authorization": True,
            "precision_warning": (
                "100people is an admission floor, not a precision guarantee. If observed "
                "CI is too wide, mark inconclusive; never add samples after seeing scores "
                "until a gate passes. New study only with new preregistration"
            ),
            "conservative_bounded_independent_person_mean_n_for_5pp_normal_proxy": math.ceil(
                (1.96 * 0.5 / 0.05) ** 2
            ),
            "proxy_note": (
                "385 applies to a bounded independent-person mean planning proxy, not "
                "exact pooled macroF1 precision"
            ),
            "simulated_planning_not_measurements": [
                head_precision(100, r) for r in [0.05, 0.2, 0.4]
            ],
            "fallback": (
                "Reject sources lacking eligible access, measured truth, identity IDs or "
                "required video/class coverage. No reuse of opened final people or "
                "synthetic rotations as real qualification"
            ),
            "application_enabled": False,
        },
    )
    save(
        "face-experiment-preregistration.json",
        {
            "source_targets": [
                "UFDD source/rights admission",
                "Official OpenImagesV5 validation face boxes",
            ],
            "max_experiments": 2,
            "experiments": [
                "Matched GPU benchmark existing full scale-switch960+1536 versus960 control",
                "Frozen conditional-detail rule development plus one admitted independent source",
            ],
            "adaptive_rule": (
                "Use1536 when no960 detection hasconfidence>=.35 or any such "
                "boxhasminsize<32px; otherwise use960. Fuse by "
                "existing32pxscale-switch/NMS.4; threshold.35"
            ),
            "no_other_threshold_grid": True,
            "admission": (
                "Source terms/annotation transformation/provenance, source grouping and "
                "duplicates checked before final inference; at least200 images and30 "
                "independent source groups, no model-conditioned exclusions"
            ),
            "numerical_gate_unchanged": {
                "F1_min": 0.8,
                "cluster_bootstrap95_lower_min": 0.8,
                "IoU": 0.5,
            },
            "scope": (
                "Independent-source face detection stress qualification only; original "
                "event-level gate is not replaced by IID image CI. Use documented source "
                "groups and report invalidity if comparable group structure unavailable"
            ),
            "application_enabled": False,
        },
    )
    checkpoint(
        {"id": "P04_FREEZE", "status": "PREREGISTERED", "head_new_final_identities_required": 100},
        (
            "Check head access/coverage, benchmark full/conditional face fusion on cached "
            "development, then admit independent source before any final inference."
        ),
    )


if __name__ == "__main__":
    main()
