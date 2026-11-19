"""Teach explicit empty phone images as background, including all-negative batches."""

import math


def validate_weight(weight):
    if type(weight) not in (int, float) or not math.isfinite(weight) or not 0.25 <= weight <= 4:
        raise ValueError("Explicit negative loss weight must be finite and within 0.25..4")
    return weight


def explicit_negative_loss(class_logits, targets, *, max_anchors=32, weight=1.0):
    import torch
    import torch.nn.functional as functional

    validate_weight(weight)
    losses = []
    for logits, target in zip(class_logits, targets, strict=True):
        if len(target["boxes"]) == 0:
            # Torchvision SSD mines negatives in proportion to matched positives;
            # an empty image otherwise contributes no classification gradient.
            background = logits.new_zeros((len(logits),), dtype=torch.int64)
            per_anchor = functional.cross_entropy(logits, background, reduction="none")
            losses.append(per_anchor.topk(min(max_anchors, len(per_anchor))).values.mean())
    return weight * sum(losses) / len(targets) if losses else class_logits.sum() * 0
