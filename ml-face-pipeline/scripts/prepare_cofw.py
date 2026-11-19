"""Acquire publisher COFW test images and author manual 68-point annotations."""

import hashlib
import json
import zipfile

from bootstrap import ROOT

from neuroproctor_face.benchmark_data import RemoteZip, Transfer


def main():
    local = ROOT / ".local/independent-v1"
    report = ROOT / "reports/independent-v1"
    transfer = Transfer(80 * 1024**2, 600, cache_directory=local / "transfer-cache")
    result = {"status": "PENDING", "charged_bytes": 0}
    try:
        path = local / "COFW_test.mat"
        if not path.exists():
            remote = RemoteZip(
                transfer,
                "https://data.caltech.edu/api/records/bc0bf-nc666/files/COFW.zip/content",
                178022021,
            )
            path.write_bytes(
                remote.read("common/xpburgos/behavior/code/pose/COFW_test.mat", 64 * 1024**2)
            )
        print(json.dumps({"cofw_test_mat_bytes": path.stat().st_size}), flush=True)
        repository = "https://api.github.com/repos/g0lnaz/cofw68-benchmark"
        commit = json.loads(transfer.fetch(repository + "/commits/master", maximum=512 * 1024))[
            "sha"
        ]
        archive_path = local / "cofw68-author-annotations.zip"
        archive_path.write_bytes(
            transfer.fetch(
                "https://codeload.github.com/g0lnaz/cofw68-benchmark/zip/" + commit,
                maximum=8 * 1024**2,
            )
        )
        annotations = local / "cofw68"
        annotations.mkdir(exist_ok=True)
        count = 0
        with zipfile.ZipFile(archive_path) as archive:
            for info in archive.infolist():
                if "/test_annotations/" in info.filename and info.filename.endswith(".mat"):
                    if info.file_size > 65536:
                        raise ValueError("Unexpected manual annotation size")
                    (annotations / info.filename.rsplit("/", 1)[-1]).write_bytes(archive.read(info))
                    count += 1
                elif info.filename.endswith("/cofw68_test_bboxes.mat"):
                    (local / "cofw68_test_bboxes.mat").write_bytes(archive.read(info))
        if count != 507:
            raise ValueError("Expected 507 author manual landmark labels")
        result.update(
            status="ACQUIRED",
            images=507,
            manual_68_annotation_files=count,
            annotation_revision=commit,
            original_image_license="CC-BY-4.0 per Caltech publisher API metadata",
            annotation_terms=(
                "Author explicitly publishes for 300-W-model benchmark use; n"
                "o separate license file"
            ),
            image_source="https://data.caltech.edu/records/bc0bf-nc666",
            annotation_source="https://github.com/g0lnaz/cofw68-benchmark",
            test_mat_sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
            annotation_archive_sha256=hashlib.sha256(archive_path.read_bytes()).hexdigest(),
            selection="Entire publisher 507-image test set; no test-derived tuning",
            training_images_used=False,
            ground_truth="Author manually annotated native 68 xy + visibility",
            nme_normalizer="GT outer eye corner distance 36 to 45 zero-based",
            failure_threshold=0.1,
            screening_targets={
                "NME_available_only_maximum": 0.08,
                "failure_rate_including_unavailable_maximum": 0.1,
            },
        )
        # Freeze protocol before model inference; original artifacts remain ignored.
        frozen = report / "cofw-protocol.json"
        if frozen.exists() and json.loads(frozen.read_text()) != {**result, "charged_bytes": 0}:
            raise ValueError("Refuse to overwrite frozen COFW protocol")
        frozen.write_text(
            json.dumps({**result, "charged_bytes": 0}, indent=2) + "\n", encoding="utf-8"
        )
    except Exception as error:
        result.update(status="FAILED", error=type(error).__name__ + ": " + str(error))
    finally:
        result["charged_bytes"] = transfer.charged
        (report / "cofw-acquisition.json").write_text(
            json.dumps(result, indent=2) + "\n", encoding="utf-8"
        )
        print(json.dumps(result), flush=True)
        transfer.client.close()


if __name__ == "__main__":
    main()
