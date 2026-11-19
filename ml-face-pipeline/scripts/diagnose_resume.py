"""Post-hoc failure attribution only; no new selection or final inference."""

from collections import Counter, defaultdict

import numpy as np
from optimization2 import ROOT, read, save

from neuroproctor_face.accuracy import detection_metrics


def face():
    old = ROOT / "reports/optimization-pass-01"
    plan = read(old / "wider-selection.json")
    predictions = read(
        ROOT / ".local/optimization-pass-01/face-final-scrfd-960-512-predictions.json"
    )
    truth = {}
    for row in plan["records"]:
        valid, ignored = [], []
        for b in row["boxes_xywh_attributes"]:
            x, y, w, h = b[:4]
            if min(w, h) > 0:
                (ignored if b[7] else valid).append([x, y, x + w, y + h])
        truth[row["id"]] = {"valid": valid, "ignore": ignored}
    groups = defaultdict(list)
    for row in plan["records"]:
        groups[row["group"]].append(row["id"])
    counts = []
    for name, ids in groups.items():
        m = detection_metrics(
            {k: truth[k] for k in ids}, {k: predictions[k] for k in ids}, threshold=0.35
        )
        counts.append(
            {
                "event": name,
                "F1": m["f1"],
                "TP": m["true_positives"],
                "FP": m["false_positives"],
                "FN": m["false_negatives"],
                "faces": m["annotated_faces"],
            }
        )
    all_counts = np.array([[r[k] for k in ["TP", "FP", "FN"]] for r in counts])
    total = all_counts.sum(axis=0)
    leaveout = total - all_counts
    values = 2 * leaveout[:, 0] / (2 * leaveout[:, 0] + leaveout[:, 1] + leaveout[:, 2])
    main = read(old / "face-final.json")["results"][0]["thresholds"]["0.35"]
    sizes = main["recall_by_minimum_face_dimension_pixels"]
    small_fn = sizes["small"]["ground_truth"] - sizes["small"]["true_positives"]
    save(
        "face-confidence-diagnosis.json",
        {
            "scope": "Post-hoc attribution, not threshold selection or new qualification",
            "fixed_threshold": 0.35,
            "event_clusters": len(counts),
            "overall_F1": main["f1"],
            "existing_event_CI95": read(old / "face-final.json")["event_bootstrap_f1_95"],
            "size_subgroups": sizes,
            "small_face_share": sizes["small"]["ground_truth"] / main["annotated_faces"],
            "small_face_FN_share": small_fn / main["false_negatives"],
            "leave_one_event_out_F1_range": [float(values.min()), float(values.max())],
            "largest_FN_events": sorted(counts, key=lambda r: -r["FN"])[:8],
            "all_events": counts,
            "gate_unchanged": True,
            "conclusion": (
                "Mostly small-face recall weakness plus heterogeneous event clusters, "
                "not just too few nominal images; counting faces as independent would "
                "understate uncertainty"
            ),
            "decision": (
                "No additional same-model final collection justified now; improve "
                "small-face recall on separate development data first. Prior tiling "
                "and RetinaR34 lost. Never remove hard events or relax the confidence "
                "gate."
            ),
            "application_enabled": False,
        },
    )
    return {
        "small_face_FN_share": small_fn / main["false_negatives"],
        "leaveout_range": [float(values.min()), float(values.max())],
    }


def verification():
    old = ROOT / "reports/optimization-pass-01"
    plan, runtime, final = [
        read(old / name)
        for name in [
            "verification-selection.json",
            "verification-runtime.json",
            "verification-final.json",
        ]
    ]
    rows = [r for r in plan["records"] if r["split"] == "final"]
    refs = {r["subject"]: r["id"] for r in rows if r["reference"]}
    failed = {r["id"] for r in runtime["extraction_failures"]}
    categories = Counter()
    for row in rows:
        if row["reference"]:
            continue
        probe_failed, ref_failed = row["id"] in failed, refs[row["subject"]] in failed
        kind = (
            "both_failed"
            if probe_failed and ref_failed
            else "probe_only_failed"
            if probe_failed
            else "reference_only_failed"
            if ref_failed
            else "scored"
        )
        categories[kind] += 1
    distributions = {}
    for name, genuine in [("genuine", True), ("impostor", False)]:
        values = [p["score"] for p in final["pairs"] if p["genuine"] == genuine]
        distributions[name] = dict(
            zip(
                ["min", "p05", "median", "p95", "max"],
                np.quantile(values, [0, 0.05, 0.5, 0.95, 1]).tolist(),
                strict=True,
            )
        )
    save(
        "verification-failure-diagnosis.json",
        {
            "scope": (
                "Cached held-out scores/failure IDs only; no re-inference or threshold fitting"
            ),
            "final_identities": 300,
            "genuine_attempt_decomposition": dict(categories),
            "failed_reference_identities": sum(r in failed for r in refs.values()),
            "metrics": final["metrics"],
            "frozen_v2_threshold_control": final["v2_frozen_control"],
            "score_quantiles": distributions,
            "confirmed_development_failure_review": (
                "Eight inspected failed development frames contain real background "
                "faces and trigger single-face refusal; source evidence is "
                "pass01/verification-development-failure-diagnostic.json"
            ),
            "alignment_and_quality": (
                "SFace alignment and quality checks succeeded for313 held-out genuine "
                "pairs; generic ValueError logging cannot attribute every other "
                "extraction refusal. No claim all319 failures are identical."
            ),
            "diagnosis": (
                "Enrollment/probe availability dominates end-to-end loss. Threshold "
                "lowering cannot repair missing references/probes. Scored FRR also "
                "shows threshold/domain sensitivity; target-cropped benchmark success "
                "would not establish full-frame security."
            ),
            "domain_limits": (
                "Uncontrolled LFW photographs with extra people differ from "
                "single-person authorized enrollment; no camera/demographic/attack "
                "labels or author-training independence proof"
            ),
            "next_requirements": (
                "Separate consented, single-person enrollment/probe cohort with "
                "subject/session/device splits; preserve refusal of multiple faces; "
                "choose threshold on development only"
            ),
            "application_enabled": False,
        },
    )
    return dict(categories)


def pad():
    old = ROOT / "reports/optimization-pass-01"
    final = read(old / "pad-final.json")
    causes = Counter(r["failure"] for r in final["records"] if r["failure"])
    save(
        "pad-review.json",
        {
            "existing_metrics": final["metrics"],
            "failure_causes": dict(causes),
            "alternative_tested": False,
            "reason": (
                "Scored print-attack error is already zero; changing classifier "
                "cannot repair all39 single-face refusals or missing acceptance "
                "criteria"
            ),
            "exact_qualification_blockers": [
                "No approved APCER/BPCER/ACER limits",
                "Onlynine fresh source IDs and photograph attacks",
                "No replay/mask/device/lighting generalization protocol",
                "39/136 unavailable frames; rates over scored frames alone are insufficient",
                "Unverified overlap with private MiniFAS training data",
            ],
            "decision": (
                "Do not spend resources on an unmotivated replacement; keep disabled "
                "and obtain proper acceptance protocol/data"
            ),
            "application_enabled": False,
        },
    )
    return dict(causes)


if __name__ == "__main__":
    print({"face": face(), "verification": verification(), "pad": pad()}, flush=True)
