"""Experimental qualification checks, separate from production registry approval.

Evidence must originate from the operator's independently verified evaluation
process. This module neither signs reports nor changes the existing model registry.
"""

import math
import re
from dataclasses import dataclass


@dataclass(frozen=True)
class DetectorEvidence:
    capability: str
    model_sha256: str
    dataset_sha256: str
    precision: float
    recall: float
    f1: float
    samples: int
    independent: bool
    fresh_holdout: bool
    labels_reviewed: bool
    leakage_review_passed: bool
    rights_review_passed: bool
    gpu_executed: bool
    video_test_passed: bool
    target_runtime_test_passed: bool
    critical_blockers: tuple[str, ...] = ()

    def status(self):
        if (
            self.capability not in {"phone", "person"}
            or not all(
                isinstance(s, str) and re.fullmatch(r"[a-f0-9]{64}", s)
                for s in (self.model_sha256, self.dataset_sha256)
            )
            or type(self.samples) is not int
            or self.samples < 1
        ):
            return "INSUFFICIENT_EVALUATION_DATA"
        metrics = (self.precision, self.recall, self.f1)
        if any(
            type(x) not in (float, int) or not math.isfinite(x) or not 0 <= x <= 1 for x in metrics
        ):
            return "INSUFFICIENT_EVALUATION_DATA"
        calculated = (
            2 * self.precision * self.recall / (self.precision + self.recall)
            if self.precision + self.recall
            else 0
        )
        if abs(calculated - self.f1) > 1e-5:
            return "INCONSISTENT_METRICS"
        if not all(
            x is True
            for x in (
                self.independent,
                self.fresh_holdout,
                self.labels_reviewed,
                self.leakage_review_passed,
                self.rights_review_passed,
            )
        ):
            return "INSUFFICIENT_EVALUATION_DATA"
        if self.f1 < 0.8:
            return "BELOW_80_PERCENT"
        if self.critical_blockers:
            return "COMPATIBILITY_BLOCKED"
        if self.gpu_executed is not True:
            return "GPU_TEST_PENDING"
        if self.video_test_passed is not True or self.target_runtime_test_passed is not True:
            return "FUNCTIONAL_TEST_PENDING"
        return "EXPERIMENTAL_ELIGIBLE"
