"""Task-specific metrics; callers must supply real, independently reviewed labels."""

import numpy as np


def directional_metrics(truth, predicted, classes):
    if len(truth) != len(predicted) or not truth or len(set(classes)) != len(classes):
        raise ValueError("Nonempty aligned labels and distinct classes required")
    if any(label not in classes for label in [*truth, *predicted]):
        raise ValueError("Unknown class in evaluation")
    matrix = np.zeros((len(classes), len(classes)), dtype=int)
    for actual, observed in zip(truth, predicted, strict=True):
        matrix[classes.index(actual), classes.index(observed)] += 1
    per_class = {}
    for index, name in enumerate(classes):
        tp, support, proposed = (
            int(matrix[index, index]),
            int(matrix[index].sum()),
            int(matrix[:, index].sum()),
        )
        precision = tp / proposed if proposed else None
        recall = tp / support if support else None
        f1 = 2 * tp / (support + proposed) if support + proposed else None
        per_class[name] = {"precision": precision, "recall": recall, "f1": f1, "support": support}
    supported = [v["f1"] for v in per_class.values() if v["support"]]
    return {
        "samples": len(truth),
        "classes": list(classes),
        "confusion_matrix": matrix.tolist(),
        "accuracy": float(np.trace(matrix) / len(truth)),
        "per_class": per_class,
        "macro_f1_supported_classes": float(np.mean(supported)),
        "non_unknown_prediction_coverage": sum(v != "UNKNOWN" for v in predicted) / len(predicted),
    }


def verification_metrics(genuine_scores, impostor_scores, *, threshold):
    genuine, impostor = _scores(genuine_scores), _scores(impostor_scores)
    if not -1 <= threshold <= 1:
        raise ValueError("Cosine threshold out of range")
    far = float(np.mean(impostor >= threshold))
    frr = float(np.mean(genuine < threshold))
    return {
        "genuine_pairs": len(genuine),
        "impostor_pairs": len(impostor),
        "threshold": threshold,
        "TAR": 1 - frr,
        "FAR": far,
        "FRR": frr,
    }


def pad_metrics(genuine_attack_scores, attack_scores, *, threshold):
    genuine, attacks = (
        _scores(genuine_attack_scores, zero_one=True),
        _scores(attack_scores, zero_one=True),
    )
    if not 0 <= threshold <= 1:
        raise ValueError("Attack threshold out of range")
    apcer, bpcer = float(np.mean(attacks < threshold)), float(np.mean(genuine >= threshold))
    return {
        "genuine_samples": len(genuine),
        "attack_samples": len(attacks),
        "threshold": threshold,
        "APCER": apcer,
        "BPCER": bpcer,
        "ACER": (apcer + bpcer) / 2,
        "attack_type_generalization": "NOT_INFERRED_FROM_POOLED_SCORES",
    }


def _scores(values, *, zero_one=False):
    scores = np.asarray(values, dtype=float)
    if (
        scores.ndim != 1
        or not scores.size
        or not np.isfinite(scores).all()
        or (scores < (0 if zero_one else -1)).any()
        or (scores > 1).any()
    ):
        raise ValueError(
            "Bounded nonempty finite scores required; abstentions need separate reporting"
        )
    return scores
