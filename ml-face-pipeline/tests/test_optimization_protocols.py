"""Security-relevant failure denominators and inclusive threshold boundaries."""

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from optimization_pad import metric  # noqa: E402
from optimization_verification import bootstrap, summarize  # noqa: E402


def test_verification_failed_probe_cannot_disappear_from_end_to_end_tar():
    pairs = [
        {"genuine": True, "score": 0.8},
        {"genuine": False, "score": 0.1},
    ]
    measured = summarize(pairs, 4, 0.5)
    assert measured["TAR"] == 1
    assert measured["TAR_end_to_end"] == 0.25
    assert measured["genuine_FTE"] == 0.75


def test_verification_threshold_accepts_equality_for_genuine_and_impostor():
    pairs = [{"genuine": same, "score": 0.5} for same in [True, False]]
    measured = summarize(pairs, 1, 0.5)
    assert measured["TAR"] == measured["FAR"] == 1


def test_cluster_bootstrap_includes_identity_with_only_extraction_failures():
    pairs = [
        {"subject": "a", "reference_subject": "a", "genuine": True, "score": 0.8},
        {"subject": "a", "reference_subject": "b", "genuine": False, "score": 0.1},
    ]
    result = bootstrap(pairs, {"a": 1, "b": 1}, 0.5)
    assert result["TAR_end_to_end"] == [0, 1]
    assert result["FAR"] == [0, 0]
    assert "cannot establish" in result["warning"]


def test_pad_attack_at_threshold_is_detected_bona_at_threshold_is_rejected():
    result = metric([{"label": label, "score": 0.5} for label in ["attack", "bona_fide"]], 0.5)
    assert result["APCER_scored"] == 0
    assert result["BPCER_scored"] == 1
    assert result["ACER_scored"] == 0.5


def test_pad_missing_scores_have_explicit_conservative_denominators():
    rows = [
        {"label": "attack", "score": 0.8},
        {"label": "attack", "score": None},
        {"label": "bona_fide", "score": 0.1},
        {"label": "bona_fide", "score": None},
    ]
    result = metric(rows, 0.5)
    assert result["ACER_scored"] == 0
    assert result["failures"] == 2
    assert result["APCER_upper_counting_unavailable_as_errors"] == 0.5
    assert result["BPCER_upper_counting_unavailable_as_errors"] == 0.5


@pytest.mark.parametrize("rows", [[], [{"label": "attack", "score": 0.8}]])
def test_pad_missing_class_cannot_report_balanced_acer(rows):
    assert metric(rows, 0.5)["ACER_scored"] is None
