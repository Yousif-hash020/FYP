import json
from pathlib import Path

import httpx
import pytest

from person_training.fetch_train_annotations import authorize, fetch


def plan():
    result = json.loads(
        (Path(__file__).parents[1] / "configs/person-miap-train-budget-proposal.json").read_text()
    )
    # This ledger becomes approved during real work; fixtures must never inherit approval.
    result["approval_status"] = "PREPARED_NOT_APPROVED"
    result.pop("approval_evidence", None)
    result.pop("approval_date", None)
    return result


def test_unapproved_metadata_fetch_refuses_before_opening_a_network_client(monkeypatch):
    def unexpected_client(*args, **kwargs):
        raise AssertionError("Unapproved fetch attempted network access")

    monkeypatch.setattr(httpx, "Client", unexpected_client)
    with pytest.raises(ValueError, match="separate explicit budget approval"):
        fetch(plan())


def test_metadata_approval_is_scoped_to_pinned_source_bytes_and_no_images_or_gpu():
    approved = {**plan(), "approval_status": "APPROVED", "approval_evidence": "test fixture only"}
    authorize(approved)
    for change in (
        {"source_url": "https://example.com/other.csv"},
        {"expected_bytes": 37065904},
        {"maximum_download_bytes": 40 * 1024**2 + 1},
        {"GPU_use": True},
        {"image_downloads": True},
        {"training_runs": 1},
        {"approval_evidence": ""},
    ):
        with pytest.raises(ValueError):
            authorize({**approved, **change})
