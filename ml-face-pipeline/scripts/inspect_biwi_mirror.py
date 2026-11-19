"""Inspect new pinned BIWI mirror ZIP directories with bounded range requests."""

import json
import re

from optimization3 import LOCAL, checkpoint, read, save

from neuroproctor_face.benchmark_data import RemoteZip, Transfer


def main():
    meta = read(LOCAL / "ZihanWang1029-BIWI-meta.json")
    revision = meta["sha"]
    tree = read(LOCAL / "biwi-tree.json")
    transfer = Transfer(16 * 1024**2, 240, cache_directory=LOCAL / "biwi-transfer-cache")
    archives = []
    try:
        for row in tree:
            if not row["path"].endswith(".zip"):
                continue
            url = f"https://huggingface.co/datasets/ZihanWang1029/BIWI/resolve/{revision}/{row['path']}"
            remote = RemoteZip(transfer, url, row["size"])
            entries = [{"name": k, "bytes": v.file_size} for k, v in remote.entries.items()]
            (LOCAL / (row["path"].split("/")[-1] + "-index.json")).write_text(
                json.dumps(entries), encoding="utf-8"
            )
            poses = [k for k in remote.entries if k.endswith("_pose.txt")]
            rgb = [k for k in remote.entries if k.endswith("_rgb.png")]
            subject_ids = sorted(
                {
                    re.search(r"(?:^|/)(\d{2})/frame_", k)[1]
                    for k in poses
                    if re.search(r"(?:^|/)(\d{2})/frame_", k)
                }
            )
            if poses:
                (LOCAL / (row["path"].split("/")[-1] + "-example-pose.txt")).write_bytes(
                    remote.read(poses[0], 64 * 1024)
                )
            archives.append(
                {
                    "path": row["path"],
                    "bytes": row["size"],
                    "archive_lfs_sha256": row["lfs"]["oid"],
                    "entries": len(entries),
                    "pose_files": len(poses),
                    "RGB_files": len(rgb),
                    "subject_sequences": subject_ids,
                    "examples": [k for k in remote.entries if not remote.entries[k].is_dir()][:5],
                }
            )
        result = {
            "source": "ZihanWang1029/BIWI",
            "revision": revision,
            "archives": archives,
            "charged_bytes": transfer.charged,
            "full_archives_downloaded": False,
            "mirror_license_claim": "MIT metadata alone does not establish original data rights",
            "license_admission": "Verify original BIWI terms before acquiring benchmark images",
            "model_configuration_frozen": True,
        }
        save("biwi-mirror-inspection.json", result)
        checkpoint(
            {
                "id": "H04_ACCESS",
                "status": "NEW_MIRROR_INDEXED",
                "evidence": "optimization-pass-03/biwi-mirror-inspection.json",
                "bytes": transfer.charged,
            },
            (
                "Validate original BIWI data terms and identity/pose convention, then "
                "freeze a subject-disjoint sample before model inference. No old pose "
                "threshold changes."
            ),
        )
        print(
            {
                "archives": [
                    {k: a[k] for k in ["path", "pose_files", "RGB_files", "subject_sequences"]}
                    for a in archives
                ],
                "bytes": transfer.charged,
            },
            flush=True,
        )
    finally:
        transfer.client.close()


if __name__ == "__main__":
    main()
