"""Freeze subject-disjoint measured-pose cohort from admitted raw BIWI images."""

import ast
import concurrent.futures
import hashlib
import zlib

import numpy as np
from optimization3 import LOCAL, OUT, checkpoint, read, save, sha

from neuroproctor_face.benchmark_data import RemoteZip, Transfer


def identities():
    tree = ast.parse((LOCAL / "biwi-official-loader.txt").read_text())
    node = next(
        n
        for n in tree.body
        if isinstance(n, ast.Assign)
        and any(isinstance(t, ast.Name) and t.id == "_sequence_to_subject_map" for t in n.targets)
    )
    return ast.literal_eval(node.value)


def pose(data):
    rows = [list(map(float, line.split())) for line in data.decode().splitlines() if line.strip()]
    value = np.array(rows)
    if value.shape != (4, 3) or not np.isfinite(value).all():
        raise ValueError("Expected publisher3x3 rotation and3D position")
    matrix = value[:3].T
    if not np.allclose(matrix @ matrix.T, np.eye(3), atol=0.003) or not np.isclose(
        np.linalg.det(matrix), 1, atol=0.003
    ):
        raise ValueError("Publisher pose is not a proper rotation")
    # Published raw-BIWI reference loader (Hopenet), never selected using predictions.
    sy = np.hypot(matrix[2, 1], matrix[2, 2])
    pitch = np.arctan2(matrix[2, 1], matrix[2, 2])
    yaw = np.arctan2(matrix[2, 0], sy)
    roll = -np.arctan2(matrix[1, 0], matrix[0, 0])
    return np.degrees([-pitch, yaw, roll]).tolist()


def key(text):
    return hashlib.sha256(text.encode()).hexdigest()


def main():
    if (OUT / "biwi-selection.json").exists():
        raise ValueError("Preserve frozen BIWI selection")
    mapping = identities()
    seq_by_subject = {}
    for sequence, subject in sorted(mapping.items()):
        seq_by_subject.setdefault(subject, sequence)
    subjects = sorted(seq_by_subject, key=lambda s: key("np-biwi-pass03-subject-" + s))
    development_subjects = subjects[:4]
    archives, indexes = {}, {}
    revision = read(LOCAL / "ZihanWang1029-BIWI-meta.json")["sha"]
    tree = [r for r in read(LOCAL / "biwi-tree.json") if r["path"].endswith(".zip")]
    candidates = []
    for archive in tree:
        entries = read(LOCAL / (archive["path"].split("/")[-1] + "-index.json"))
        indexes[archive["path"]] = entries
        for subject in subjects:
            sequence = seq_by_subject[subject]
            names = sorted(
                r["name"]
                for r in entries
                if r["name"].startswith(sequence + "/") and r["name"].endswith("_pose.txt")
            )
            if not names:
                continue
            reference_pool = names[:10]
            pool = sorted(names[10:], key=lambda n: key("np-biwi-pass03-probe-" + n))[:25]
            candidates.extend(
                {
                    "pose": n,
                    "subject": subject,
                    "sequence": sequence,
                    "split": "development" if subject in development_subjects else "final",
                    "archive": archive["path"],
                    "reference_candidate": n in reference_pool,
                }
                for n in [*reference_pool, *pool]
            )
    assert len(candidates) == 700 and len(subjects) == 20
    save(
        "biwi-protocol.json",
        {
            "source": "ZihanWang1029/BIWI",
            "revision": revision,
            "terms": (
                "Original ETH dataset permits noncommercial university "
                "research/education; mirrorMIT metadata does not replace original "
                "terms"
            ),
            "terms_reference": (
                "https://huggingface.co/datasets/ETHZurich/biwi_kinect_head_pose#licensing-information"
            ),
            "subject_mapping_source_sha256": sha(LOCAL / "biwi-official-loader.txt"),
            "development_subjects": development_subjects,
            "final_subjects": subjects[4:],
            "one_sequence_per_identity": seq_by_subject,
            "duplicate_sessions_excluded": True,
            "config_frozen": {
                "model_sha256": "9bdcd0e072df0d21e92288b40ea1d1b3cf7173c44728ab9c45c4d673f361e018",
                "margin": 0.15,
                "axis_signs": [-1, 1, 1],
                "yaw_threshold": 20,
                "pitch_threshold": 5,
                "roll_threshold": 20,
            },
            "ground_truth": (
                "Measured publisher rotation, transpose and Euler convention as "
                "pinned raw-BIWI Hopenet loader; pitch down=-pitch, yaw=published "
                "yaw, roll=published roll"
            ),
            "ground_truth_labels": {
                "yaw": 20,
                "pitch": 15,
                "roll": 20,
                "priority": "yaw then pitch then roll; elseFORWARD",
            },
            "reference": (
                "Minimum measured angle-norm among first10 frames in each selected "
                "sequence; reference excluded from25 hash-selected probes; GT and "
                "predictions each subtract their own reference angles"
            ),
            "probes_selected_without_predictions": True,
            "population_CI": "2000 canonical-identity cluster bootstrap resamples, seed20261031",
            "failures": "Unavailable reference or probe yieldsUNKNOWN; no dropped image attempts",
            "pretraining_caveat": (
                "No local BIWI training/tuning; complete upstream model-training and "
                "benchmark-selection independence cannot be proved"
            ),
            "full_archive_hash_not_verified": True,
            "member_integrity": (
                "Pinned mirror directory, ZIP size and CRC32, per-image SHA256; no "
                "false claim original author checksum"
            ),
            "application_enabled": False,
        },
    )
    transfer = Transfer(256 * 1024**2, 1200, cache_directory=LOCAL / "biwi-transfer-cache")
    folder = LOCAL / "biwi"
    folder.mkdir(exist_ok=True)
    try:
        for archive in tree:
            url = f"https://huggingface.co/datasets/ZihanWang1029/BIWI/resolve/{revision}/{archive['path']}"
            archives[archive["path"]] = RemoteZip(transfer, url, archive["size"])

        def annotations(row):
            path = folder / (key(row["pose"])[:24] + "-pose.txt")
            if not path.exists():
                path.write_bytes(archives[row["archive"]].read(row["pose"], 64 * 1024))
            return {**row, "truth_angles": pose(path.read_bytes()), "pose_sha256": sha(path)}

        with concurrent.futures.ThreadPoolExecutor(4) as pool:
            annotated = list(pool.map(annotations, candidates))
        selected = []
        for subject in subjects:
            group = [r for r in annotated if r["subject"] == subject]
            reference = min(
                (r for r in group if r["reference_candidate"]),
                key=lambda r: np.linalg.norm(r["truth_angles"]),
            )
            selected.extend(
                {**r, "is_reference": r is reference}
                for r in group
                if not r["reference_candidate"] or r is reference
            )
        save(
            "biwi-selection.json",
            {
                "records": selected,
                "references": 20,
                "probes": 500,
                "frozen_before_image_predictions": True,
            },
        )

        def images(row):
            member = row["pose"].replace("_pose.txt", "_rgb.png")
            path = folder / (key(member)[:24] + ".png")
            if not path.exists():
                path.write_bytes(archives[row["archive"]].read(member))
            return {
                "id": row["pose"],
                "path": path.relative_to(LOCAL).as_posix(),
                "sha256": sha(path),
                "bytes": path.stat().st_size,
            }

        with concurrent.futures.ThreadPoolExecutor(4) as pool:
            files = list(pool.map(images, selected))
        assert len({r["sha256"] for r in files}) == len(files), (
            "Duplicate RGB admission requires review"
        )
        save("biwi-files.json", files)
        save(
            "biwi-acquisition.json",
            {
                "images": len(files),
                "identities": 20,
                "charged_bytes": transfer.charged,
                "maximum_bytes": transfer.maximum_bytes,
                "neural_training": False,
            },
        )
        checkpoint(
            {
                "id": "H04_DATA",
                "status": "ADMITTED",
                "identities": 20,
                "development_identities": 4,
                "final_identities": 16,
                "images": len(files),
                "bytes": transfer.charged,
                "evidence": "optimization-pass-03/biwi-protocol.json",
            },
            (
                "Check measured-pose convention and image pairing on BIWI development "
                "only; frozen model/config. Then open the16-identity final exactly "
                "once if acquisition checks pass."
            ),
        )
        print({"images": len(files), "identities": 20, "bytes": transfer.charged}, flush=True)
    finally:
        transfer.client.close()


def resume_images():
    """One bounded continuation after the original worker has exited."""
    import cv2

    if (OUT / "biwi-files.json").exists():
        raise ValueError("Acquisition already complete; no repeated downloads")
    selected = read(OUT / "biwi-selection.json")["records"]
    plan = read(OUT / "biwi-acquisition-resume-plan.json")
    revision = read(LOCAL / "ZihanWang1029-BIWI-meta.json")["sha"]
    archives = {}
    transfer = Transfer(
        plan["remaining_transfer_cap_bytes"],
        plan["resume_wall_seconds"],
        cache_directory=LOCAL / "biwi-transfer-cache",
    )
    reused = []
    try:
        for archive in read(LOCAL / "biwi-tree.json"):
            if not archive["path"].endswith(".zip"):
                continue
            archives[archive["path"]] = RemoteZip(
                transfer,
                f"https://huggingface.co/datasets/ZihanWang1029/BIWI/resolve/{revision}/{archive['path']}",
                archive["size"],
            )

        def acquire(row):
            member = row["pose"].replace("_pose.txt", "_rgb.png")
            info = archives[row["archive"]].entries[member]
            path = LOCAL / "biwi" / (key(member)[:24] + ".png")
            valid = (
                path.exists()
                and path.stat().st_size == info.file_size
                and zlib.crc32(path.read_bytes()) & 0xFFFFFFFF == info.CRC
            )
            if valid:
                reused.append(row["pose"])
            else:
                path.write_bytes(archives[row["archive"]].read(member))
            image = cv2.imread(str(path))
            if image is None or image.shape != (480, 640, 3):
                raise ValueError("Unexpected source RGB shape; no silent exclusion")
            return {
                "id": row["pose"],
                "path": path.relative_to(LOCAL).as_posix(),
                "sha256": sha(path),
                "bytes": path.stat().st_size,
            }

        with concurrent.futures.ThreadPoolExecutor(plan["outer_workers"]) as pool:
            files = list(pool.map(acquire, selected))
        assert len({r["sha256"] for r in files}) == len(files)
        save("biwi-files.json", files)
        save(
            "biwi-acquisition-resumed.json",
            {
                "images": len(files),
                "canonical_identities": 20,
                "completed_images_reused": len(reused),
                "additional_transfer_bytes": transfer.charged,
                "additional_transfer_cap": transfer.maximum_bytes,
                "selection_changed": False,
                "original_acquisition_log_preserved": True,
                "all_member_CRC_and_SHA256_checked": True,
            },
        )
        checkpoint(
            {
                "id": "H04_ACQUISITION_RESUME",
                "status": "COMPLETE",
                "images": len(files),
                "reused": len(reused),
                "additional_bytes": transfer.charged,
                "evidence": "optimization-pass-03/biwi-acquisition-resumed.json",
            },
            (
                "Run the frozen16-identity final head evaluation once, followed by "
                "final SFace comparison using its existing development threshold; no "
                "final-driven calibration changes."
            ),
        )
        print(
            {"images": len(files), "reused": len(reused), "additional_bytes": transfer.charged},
            flush=True,
        )
    finally:
        transfer.client.close()


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser()
    parser.add_argument(
        "action", nargs="?", default="prepare", choices=["prepare", "resume-images"]
    )
    {"prepare": main, "resume-images": resume_images}[parser.parse_args().action]()
