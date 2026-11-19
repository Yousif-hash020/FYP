import base64
import hashlib
import io
import json
from pathlib import Path

import httpx
import pytest
from PIL import Image

from person_training import acquire_images
from phone_training.transfer_budget import TransferBudget


def proposal():
    result = json.loads(
        (
            Path(__file__).parents[1] / "configs/person-image-acquisition-budget-proposal.json"
        ).read_text()
    )
    result["approval_status"] = "PREPARED_NOT_APPROVED"
    result.pop("approval_evidence", None)
    return result


def test_unapproved_image_acquisition_refuses_before_input_reads_or_side_effects(monkeypatch):
    def unexpected_inputs():
        raise AssertionError("Unapproved acquisition tried to read or mutate input state")

    monkeypatch.setattr(acquire_images, "load_inputs", unexpected_inputs)
    with pytest.raises(ValueError, match="separate explicit budget approval"):
        acquire_images.run(proposal())


def test_scope_rejects_changed_input_budgets_gpu_training_and_heldout_paths():
    approved = {
        **proposal(),
        "approval_status": "APPROVED",
        "approval_evidence": "engineering fixture",
    }
    acquire_images.authorize(approved)
    for changed in (
        {"maximum_download_bytes": 128 * 1024**2 + 1},
        {"GPU_use": True},
        {"training_runs": 1},
        {"test_media_access": True},
        {"review_plan_sha256": "0" * 64},
        {"workers": 5},
    ):
        with pytest.raises(ValueError):
            acquire_images.authorize({**approved, **changed})
    for ident, split in (("../escape", "train"), ("0" * 16, "test")):
        with pytest.raises(ValueError):
            acquire_images.canonical_url(ident, split)


def fixture_image():
    stream = io.BytesIO()
    Image.new("RGB", (96, 96), (40, 90, 120)).save(stream, format="JPEG")
    return stream.getvalue()


def test_pinned_image_body_is_hashed_decoded_charged_once_and_kept_pending(tmp_path):
    body = fixture_image()
    candidate = {
        "id": "0" * 15 + "1",
        "official_split": "train",
        "boxes": [[0.1, 0.2, 0.4, 0.8]],
        "person_count_ground_truth": None,
    }
    url = acquire_images.canonical_url(candidate["id"], "train")
    head = {"url": url, "bytes": len(body), "etag": '"fixture-version"'}
    calls = []

    def transport(request):
        calls.append(request.method)
        assert request.headers["if-match"] == head["etag"]
        headers = {
            "Content-Type": "image/jpeg",
            "Content-Length": str(len(body)),
            "ETag": head["etag"],
            "Content-MD5": base64.b64encode(
                hashlib.md5(body, usedforsecurity=False).digest()
            ).decode(),
        }
        return httpx.Response(
            200, headers=headers, content=body if request.method == "GET" else b""
        )

    budget = TransferBudget(tmp_path / "ledger.json", maximum_bytes=4096, plan_sha256="fixture")
    with httpx.Client(transport=httpx.MockTransport(transport)) as client:
        first = acquire_images.acquire_one(client, candidate, head, tmp_path, budget)
        second = acquire_images.acquire_one(client, candidate, head, tmp_path, budget)
    assert calls == ["HEAD", "GET"] and budget.received == len(body)
    assert first["sha256"] == second["sha256"] == hashlib.sha256(body).hexdigest()
    assert first["width"] == first["height"] == 96 and first["review_status"] == "PENDING"
    assert first["model_use_admitted"] is False and first["person_count_ground_truth"] is None


def test_changed_source_version_cannot_open_an_image_body_or_spend_transfer_budget(tmp_path):
    candidate = {"id": "0" * 15 + "2", "official_split": "validation", "boxes": []}
    expected = {
        "url": acquire_images.canonical_url(candidate["id"], "validation"),
        "bytes": 100,
        "etag": '"original-version"',
    }
    calls = []

    def transport(request):
        calls.append(request.method)
        return httpx.Response(
            200,
            headers={
                "Content-Type": "image/jpeg",
                "Content-Length": "100",
                "ETag": '"changed-version"',
            },
        )

    budget = TransferBudget(tmp_path / "ledger.json", maximum_bytes=4096, plan_sha256="fixture")
    with httpx.Client(transport=httpx.MockTransport(transport)) as client:
        with pytest.raises(ValueError, match="version/size/type changed"):
            acquire_images.acquire_one(client, candidate, expected, tmp_path, budget)
    assert calls == ["HEAD"] and budget.received == 0
    assert not list(tmp_path.rglob("*.jpg"))


def test_failed_buffered_body_keeps_a_conservative_charge_instead_of_refunding_it(tmp_path):
    candidate = {"id": "0" * 15 + "3", "official_split": "train", "boxes": []}
    expected = {
        "url": acquire_images.canonical_url(candidate["id"], "train"),
        "bytes": 1000,
        "etag": '"fixed-version"',
    }

    class InterruptedBody(httpx.SyncByteStream):
        def __iter__(self):
            yield b"buffered bytes"
            raise httpx.ReadTimeout("fixture interrupted before the download iterator flushes")

    def transport(request):
        headers = {"Content-Type": "image/jpeg", "Content-Length": "1000", "ETag": expected["etag"]}
        return httpx.Response(
            200, headers=headers, stream=InterruptedBody() if request.method == "GET" else None
        )

    budget = TransferBudget(tmp_path / "ledger.json", maximum_bytes=4096, plan_sha256="fixture")
    with httpx.Client(transport=httpx.MockTransport(transport)) as client:
        with pytest.raises(httpx.ReadTimeout):
            acquire_images.acquire_one(client, candidate, expected, tmp_path, budget)
    assert budget.received == 1000 and budget.remaining == 3096
    assert not list(tmp_path.rglob("*.receipt.json"))
