"""Acquire only the separately approved, version-pinned person image review cohort."""

import argparse
import json
import re
import shutil
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from pathlib import Path

import httpx

from phone_training.acquire import download
from phone_training.data import (
    CC_BY,
    audit_records,
    canonical_hash,
    digest,
    inspect_image,
    safe_path,
)
from phone_training.transfer_budget import TransferBudget

ROOT = Path("D:/NeuroProctorML/datasets/person-openimages-v1")
OUTPUT = ROOT / "image-acquisition-v1"
INPUTS = {
    "review": (
        ROOT / "image-review-plan-v1.json",
        "5e36c701505d1cefa3c54280f9d013eb39bed5786213c16617582425a563c60c",
    ),
    "training_candidate": (
        ROOT / "train-candidate-plan-v2.json",
        "77fb4a43068e269f428e0e53ef4dcc50ec7c12f39ef34360d8f8cb6975f6f7ae",
    ),
    "validation_candidate": (
        ROOT / "validation-candidate-plan-v2.json",
        "c69830e7b1c5d8e8a1efe4e07ffb4b494c0c7802fafc32165fe098488931b652",
    ),
    "head_report": (
        Path("ml/reports/person-image-head-preflight-v2-20261024.json"),
        "f12b3d1cebcd725a27c797e0954dd15051411bf5bf031e04cc25e0636215405a",
    ),
    "rights_report": (
        Path("ml/reports/person-image-rights-preparation-20261024.json"),
        "f0eace0b6652c01eed92af235272a09974d1a3956eb00c5a1b916614d69e480e",
    ),
}


def canonical_url(ident, split):
    if (
        not isinstance(ident, str)
        or not re.fullmatch(r"[0-9a-f]{16}", ident)
        or split not in ("train", "validation")
    ):
        raise ValueError("Only frozen train/validation image IDs are allowed")
    return f"https://open-images-dataset.s3.amazonaws.com/{split}/{ident}.jpg"


def authorize(budget):
    if (
        budget.get("approval_status") != "APPROVED"
        or not isinstance(budget.get("approval_evidence"), str)
        or not budget["approval_evidence"].strip()
    ):
        raise ValueError("Person image acquisition requires separate explicit budget approval")
    exact = {
        "schema_version": "1",
        "purpose": "ONE_FROZEN_PERSON_IMAGE_ACQUISITION_AND_REVIEW",
        "maximum_download_bytes": 128 * 1024**2,
        "maximum_additional_disk_bytes": 512 * 1024**2,
        "maximum_image_bytes": 2 * 1024**2,
        "minimum_free_disk_bytes": 20 * 1024**3,
        "workers": 4,
        "expected_images": 256,
        "declared_image_body_bytes": 82959482,
        "additional_metadata_weight_or_framework_downloads": False,
        "test_media_access": False,
        "GPU_use": False,
        "training_runs": 0,
        "automatic_replacement_or_training": False,
    }
    if any(type(budget.get(k)) is not type(v) or budget[k] != v for k, v in exact.items()):
        raise ValueError("Image authorization differs from the prepared resource scope")
    for name, (_, expected) in INPUTS.items():
        key = name + "_sha256" if name.endswith("report") else name + "_plan_sha256"
        if budget.get(key) != expected:
            raise ValueError("Image authorization input hash changed")
    if Path(budget["output_directory"]) != OUTPUT:
        raise ValueError("Image acquisition output changed")
    for name in ("review", "head_report", "rights_report"):
        key = name + "_path" if name.endswith("report") else name + "_plan_path"
        if Path(budget[key]) != INPUTS[name][0]:
            raise ValueError("Image acquisition input path changed")


def load_inputs():
    documents = {}
    for name, (path, expected) in INPUTS.items():
        if digest(path) != expected:
            raise ValueError("Frozen image acquisition input changed")
        documents[name] = json.loads(path.read_text(encoding="utf-8"))
    review = documents["review"]["samples"]
    candidates = (
        documents["training_candidate"]["selected"] + documents["validation_candidate"]["selected"]
    )
    head_report = documents["head_report"]
    heads = {r["id"]: r for r in head_report["records"]}
    source = {r["id"]: r for r in candidates}
    if (
        head_report["status"] != "HEAD_PREFLIGHT_COMPLETE"
        or len(heads) != 256
        or len(source) != 256
        or len(review) != 256
        or len({r["id"] for r in review}) != 256
        or {r["id"] for r in review} != set(heads)
        or set(heads) != set(source)
    ):
        raise ValueError("Incomplete, duplicate or inconsistent frozen cohort")
    for row in review:
        candidate, head = source[row["id"]], heads[row["id"]]
        url = canonical_url(row["id"], row["split"])
        if (
            url != row["image_url"]
            or url != head["url"]
            or head["status"] != "HEAD_VERIFIED"
            or candidate["official_split"] != row["split"]
            or head["split"] != row["split"]
            or not 0 < head["bytes"] <= 2 * 1024**2
            or not isinstance(head["etag"], str)
            or candidate["license_url"] != CC_BY
            or row["source_image_license_claim"] != CC_BY
            or canonical_hash(candidate["attribution"]) != candidate["rights_evidence_sha256"]
            or row["attribution_sha256"] != candidate["rights_evidence_sha256"]
            or row["relative_path"] != f"images/{row['split']}/{row['id']}.jpg"
        ):
            raise ValueError("Frozen source/version/attribution binding mismatch")
    return candidates, heads


class PinnedClient:
    def __init__(self, client, expected):
        self.client, self.expected = client, expected

    def _headers(self, url, headers=None):
        if url != self.expected["url"]:
            raise ValueError("Unexpected acquisition URL")
        return {"Accept-Encoding": "identity", **(headers or {}), "If-Match": self.expected["etag"]}

    def head(self, url):
        response = self.client.head(url, headers=self._headers(url))
        response.raise_for_status()
        if (
            response.headers.get("etag") != self.expected["etag"]
            or int(response.headers.get("content-length", "0")) != self.expected["bytes"]
            or "image/jpeg" not in response.headers.get("content-type", "")
        ):
            raise ValueError("Image version/size/type changed before body acquisition")
        return response

    @contextmanager
    def stream(self, method, url, *, headers):
        if method != "GET":
            raise ValueError("Unexpected acquisition method")
        with self.client.stream(method, url, headers=self._headers(url, headers)) as response:
            response.raise_for_status()
            offset = 0
            if "Range" in headers:
                match = re.fullmatch(r"bytes=(\d+)-", headers["Range"])
                if match is None:
                    raise ValueError("Unexpected image resume range")
                offset = int(match[1])
            if (
                response.headers.get("etag") != self.expected["etag"]
                or int(response.headers.get("content-length", "0"))
                != self.expected["bytes"] - offset
            ):
                raise ValueError("Image response version or remaining size changed")
            yield response


class ConservativeTransfer:
    """Cover bytes buffered inside a failed HTTP iterator by charging its reservation."""

    def __init__(self, transfer):
        self.transfer = transfer
        self.remaining = {}

    def reserve(self, count):
        token = self.transfer.reserve(count)
        self.remaining[token] = count
        return token

    def charge(self, count, *, reservation):
        self.transfer.charge(count, reservation=reservation)
        self.remaining[reservation] -= count

    def release(self, token):
        # A short/failed read can hide received bytes in httpx's chunk buffer.
        remainder = self.remaining.pop(token)
        if remainder:
            self.transfer.charge(remainder, reservation=token)
        self.transfer.release(token)


def acquire_one(client, candidate, expected, output, transfer):
    url = canonical_url(candidate["id"], candidate["official_split"])
    if url != expected["url"] or not 0 < expected["bytes"] <= 2 * 1024**2:
        raise ValueError("Unexpected frozen image source/size")
    relative = f"images/{candidate['official_split']}/{candidate['id']}.jpg"
    path = safe_path(output, relative)
    receipt = download(
        PinnedClient(client, expected),
        url,
        path,
        cap=2 * 1024**2,
        disk_floor=20 * 1024**3,
        budget=ConservativeTransfer(transfer),
    )
    if receipt["etag"] != expected["etag"] or receipt["bytes"] != expected["bytes"]:
        raise ValueError("Cached image no longer matches the frozen version")
    decoded = inspect_image(path)
    return {
        **candidate,
        **decoded,
        "split": candidate["official_split"],
        "presence": bool(candidate["boxes"]),
        "label_basis": "publisher_human_boxes" if candidate["boxes"] else "human_verified_absence",
        "relative_path": relative,
        "acquisition": receipt,
        "review_status": "PENDING",
        "license_evidence_level": "PUBLISHER_METADATA_CC_BY_2_0",
        "individual_source_license_verification": "NOT_VERIFIED",
        "model_use_admitted": False,
    }


def run(budget):
    # Authorize before input reads, output creation, image HEAD/GET or ledger mutation.
    authorize(budget)
    candidates, heads = load_inputs()
    if shutil.disk_usage(ROOT).free < budget["minimum_free_disk_bytes"]:
        raise ValueError("Insufficient free disk")
    if OUTPUT.is_symlink():
        raise ValueError("Image acquisition output must not be a symlink")
    OUTPUT.mkdir(exist_ok=True)
    transfer = TransferBudget(
        OUTPUT / "transfer-ledger.json",
        maximum_bytes=budget["maximum_download_bytes"],
        plan_sha256=canonical_hash(budget),
    )
    records, failures = [], []

    def worker(candidate):
        try:
            with httpx.Client(
                timeout=httpx.Timeout(20, connect=8), follow_redirects=False
            ) as client:
                return acquire_one(
                    client, candidate, heads[candidate["id"]], OUTPUT, transfer
                ), None
        except (httpx.HTTPError, ValueError, OSError) as exc:
            return None, {
                "id": candidate["id"],
                "split": candidate["official_split"],
                "error_type": type(exc).__name__,
                "reason": str(exc)[:240],
            }

    with ThreadPoolExecutor(max_workers=4) as pool:
        for count, (record, failure) in enumerate(pool.map(worker, candidates), 1):
            if record is not None:
                records.append(record)
                (OUTPUT / "raw-records.json").write_text(
                    json.dumps(records, indent=2), encoding="utf-8"
                )
            else:
                failures.append(failure)
            if count % 16 == 0:
                print(
                    json.dumps(
                        {
                            "processed": count,
                            "acquired": len(records),
                            "failed": len(failures),
                            "charged_transfer_bytes": transfer.received,
                        }
                    ),
                    flush=True,
                )
    audit = None
    if len(records) >= 3:
        _, audit = audit_records(records)
    report = {
        "status": "ACQUIRED_REVIEW_PENDING"
        if len(records) == 256
        else "PARTIAL_ACQUISITION_REVIEW_PENDING",
        "processed_candidates": len(candidates),
        "acquired_images": len(records),
        "failures": failures,
        "charged_transfer_bytes": transfer.received,
        "transfer_accounting": "Failures charge remaining reservation, including buffered bytes",
        "metadata_geometry_duplicate_audit": audit,
        "annotation_review": "PENDING",
        "individual_source_license_verification": "NOT_VERIFIED",
        "ready_for_training": False,
        "model_use_admitted": False,
        "GPU_used": False,
        "training_runs": 0,
        "test_media_access": False,
        "approval": budget,
    }
    (OUTPUT / "acquisition-report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    if (
        sum(p.stat().st_size for p in OUTPUT.rglob("*") if p.is_file())
        > budget["maximum_additional_disk_bytes"]
    ):
        raise ValueError("Image acquisition output exceeded disk bound")
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--budget", type=Path, required=True)
    args = parser.parse_args()
    result = run(json.loads(args.budget.read_text(encoding="utf-8")))
    print(
        json.dumps(
            {
                "status": result["status"],
                "acquired": result["acquired_images"],
                "charged_bytes": result["charged_transfer_bytes"],
            }
        )
    )


if __name__ == "__main__":
    main()
