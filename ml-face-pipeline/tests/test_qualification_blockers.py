"""Joint failure causality and refusal of fabricated/leaky collection manifests."""

import hashlib
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from qualification5 import joint_cause  # noqa: E402
from validate_capture5 import checked_file, validate  # noqa: E402


@pytest.mark.parametrize(
    "ref,probe,accept,expected",
    [
        (False, False, None, "REFERENCE_AND_PROBE_UNAVAILABLE"),
        (False, True, None, "REFERENCE_ONLY_UNAVAILABLE"),
        (True, False, None, "PROBE_ONLY_UNAVAILABLE"),
        (True, True, False, "SIMILARITY_REJECTED"),
        (True, True, True, "ACCEPTED"),
    ],
)
def test_joint_attribution_never_implies_reference_fix_recovers_invalid_probe(
    ref, probe, accept, expected
):
    assert joint_cause(ref, probe, accept) == expected


def test_missing_similarity_cannot_be_classified_as_accepted():
    with pytest.raises(ValueError):
        joint_cause(True, True)


def test_empty_unapproved_capture_template_is_not_a_pass(tmp_path):
    result = validate({"approval_status": "NOT_APPROVED", "recordings": []}, tmp_path)
    assert result["status"] == "NOT_ADMITTED"
    assert not result["qualification_coverage_met"] and not result["qualified"]


def test_capture_path_cannot_escape_owned_dataset_root(tmp_path):
    with pytest.raises(ValueError, match="escaping"):
        checked_file(tmp_path, "../elsewhere.mp4", "x" * 64)


def record_fixture(tmp_path):
    def artifact(name, content):
        path = tmp_path / name
        path.write_bytes(content)
        return hashlib.sha256(content).hexdigest()

    digest = artifact("consent.txt", b"TEST_FIXTURE_NOT_ACTUAL_HUMAN_APPROVAL")
    video = artifact("video.bin", b"TEST_ONLY_NO_VIDEO_QUALIFICATION")
    truth = artifact("rig.txt", b"INDEPENDENT_INSTRUMENT_TEST_FIXTURE")
    annotation = artifact(
        "angles.csv",
        b"timestamp_ms,episode_id,head_visible,pitch_deg,yaw_deg,roll_deg\n0,a,1,0,0,0\n3000,a,1,0,0,0\n",
    )
    return {
        "subject_key": "fixture",
        "session_id": "one",
        "split": "development",
        "consent_scope": "FACIAL_AI_NONCOMMERCIAL_RESEARCH",
        "consent_status": "GRANTED",
        "withdrawn": False,
        "consent_record": "consent.txt",
        "consent_sha256": digest,
        "truth_origin": "INDEPENDENT_MEASURED_ROTATION",
        "measurement_record": "rig.txt",
        "measurement_sha256": truth,
        "video": "video.bin",
        "video_sha256": video,
        "annotation": "angles.csv",
        "annotation_sha256": annotation,
    }


def approved_fixture(tmp_path, recordings):
    path = tmp_path / "approval.txt"
    path.write_bytes(b"TEST_FIXTURE_NOT_HUMAN_APPROVAL")
    return {
        "approval_status": "APPROVED_RESEARCH_COLLECTION",
        "recordings": recordings,
        "approval_record": "approval.txt",
        "approval_sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
    }


def test_valid_manifest_checks_do_not_claim_media_or_model_qualification(tmp_path):
    result = validate(approved_fixture(tmp_path, [record_fixture(tmp_path)]), tmp_path)
    assert result["status"] == "INPUT_CHECKS_PASSED"
    assert not result["qualified"] and not result["media_decode_verified"]


def test_same_subject_cannot_appear_in_both_splits(tmp_path):
    row = record_fixture(tmp_path)
    other = {**row, "session_id": "two", "split": "qualification"}
    result = validate(approved_fixture(tmp_path, [row, other]), tmp_path)
    assert "Development/qualification subject overlap" in result["errors"]


@pytest.mark.parametrize(
    "patch",
    [
        {"consent_status": "DECLINED"},
        {"withdrawn": True},
        {"truth_origin": "HEAD_MODEL_PREDICTIONS"},
    ],
)
def test_no_consent_or_model_generated_truth_is_admitted(tmp_path, patch):
    row = {**record_fixture(tmp_path), **patch}
    assert validate(approved_fixture(tmp_path, [row]), tmp_path)["status"] == "NOT_ADMITTED"
