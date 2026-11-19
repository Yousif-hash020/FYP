import pytest

from phone_training.transfer_budget import TransferBudget


def test_transfer_budget_survives_restart_and_cannot_reset_or_rebind(tmp_path):
    path = tmp_path / "ledger.json"
    budget = TransferBudget(path, maximum_bytes=100, plan_sha256="a" * 64)
    budget.charge(70)
    resumed = TransferBudget(path, maximum_bytes=100, plan_sha256="a" * 64)
    assert resumed.remaining == 30
    with pytest.raises(ValueError, match="exhausted"):
        resumed.charge(31)
    assert resumed.remaining == 30
    with pytest.raises(ValueError, match="another plan"):
        TransferBudget(path, maximum_bytes=200, plan_sha256="a" * 64)
    with pytest.raises(ValueError, match="another plan"):
        TransferBudget(path, maximum_bytes=100, plan_sha256="b" * 64)


def test_concurrent_charges_cannot_overspend_the_shared_budget(tmp_path):
    from concurrent.futures import ThreadPoolExecutor

    budget = TransferBudget(tmp_path / "ledger.json", maximum_bytes=100, plan_sha256="a" * 64)

    def charge():
        try:
            budget.charge(60)
            return True
        except ValueError:
            return False

    with ThreadPoolExecutor(max_workers=2) as executor:
        results = list(executor.map(lambda _: charge(), range(2)))
    assert sorted(results) == [False, True]
    assert budget.received == 60 and budget.remaining == 40


def test_inflight_reservations_cannot_overcommit_or_reset_after_interruption(tmp_path):
    path = tmp_path / "ledger.json"
    budget = TransferBudget(path, maximum_bytes=100, plan_sha256="a" * 64)
    token = budget.reserve(60)
    with pytest.raises(ValueError, match="exhausted"):
        budget.reserve(41)
    budget.charge(20, reservation=token)
    assert budget.received == 20 and budget.remaining == 40
    restored = TransferBudget(path, maximum_bytes=100, plan_sha256="a" * 64)
    assert restored.received == 60 and restored.remaining == 40


def test_download_can_consume_exact_remaining_reservation(tmp_path):
    import httpx

    from phone_training.acquire import download

    def respond(request):
        return httpx.Response(
            200,
            headers={"content-length": "4", "etag": '"fixed"'},
            content=b"data" if request.method == "GET" else b"",
        )

    budget = TransferBudget(tmp_path / "ledger.json", maximum_bytes=4, plan_sha256="a" * 64)
    with httpx.Client(transport=httpx.MockTransport(respond)) as client:
        receipt = download(
            client,
            "https://example.org/image",
            tmp_path / "image.jpg",
            cap=4,
            disk_floor=0,
            budget=budget,
        )
    assert receipt["bytes"] == 4 and budget.received == 4 and budget.remaining == 0
