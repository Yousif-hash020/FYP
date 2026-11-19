"""Freeze genuinely new image selections before any v2 candidate inference."""

import concurrent.futures
import hashlib
import io
import tarfile
import zipfile
from collections import defaultdict

import cv2
from study_v2 import DATA1, LOCAL, REPORT, V1, assert_v1, load, save, sha

from neuroproctor_face.benchmark_data import RemoteZip, Transfer

REV = "db171f1b7fedf4d3453e81297ff02f9915356d19"
BASE = f"https://huggingface.co/datasets/CUHK-CSE/wider_face/resolve/{REV}/data/"


def main():
    assert_v1()
    transfer = Transfer(192 * 1024**2, 1200, cache_directory=LOCAL / "transfer-cache")
    if not (REPORT / "wider-selection.json").exists():
        with zipfile.ZipFile(io.BytesIO((DATA1 / "wider_face_split.zip").read_bytes())) as archive:
            lines = iter(
                archive.read("wider_face_split/wider_face_val_bbx_gt.txt").decode().splitlines()
            )
        groups = defaultdict(list)
        previous = {r["id"] for r in load("wider-selection.json", V1)["records"]}
        for name in lines:
            n = int(next(lines))
            boxes = [list(map(int, next(lines).split())) for _ in range(max(1, n))]
            if name not in previous:
                groups[name.split("/")[0]].append(
                    {"id": name, "boxes_xywh_attributes": boxes if n else []}
                )
        devgroups = {
            r["group"]
            for r in load("wider-selection.json", V1)["records"]
            if r["split"] == "development"
        }
        rows = []
        for group in sorted(groups):
            split = "development" if group in devgroups else "final"
            chosen = sorted(
                groups[group],
                key=lambda r: hashlib.sha256(("np-fresh-2" + r["id"]).encode()).hexdigest(),
            )[: 6 if split == "development" else 4]
            rows.extend({**r, "group": group, "split": split} for r in chosen)
        save(
            "wider-selection.json",
            {
                "source": BASE + "WIDER_val.zip",
                "revision": REV,
                "license": (
                    "CC BY-NC-ND4; internal noncommercial evaluation, no media redistribution"
                ),
                "selected_before_v2_predictions": True,
                "all_v1_images_excluded": True,
                "group_protocol": (
                    "v2 event-disjoint; old event membership retained, new images; "
                    "subjects unavailable"
                ),
                "pretraining_caveat": (
                    "WIDER-pretrained models may have author-selected "
                    "hyperparameters using publisher validation; fresh locally, "
                    "not certifiable unseen to authors"
                ),
                "metric": (
                    "all-valid faces micro F1 at IoU .5; missing predictions FN; "
                    "ignored invalid boxes; not official WIDER AP"
                ),
                "qualification_gate": (
                    "F1>=.80 and event-bootstrap lower95>=.80 plus bounded "
                    "functional/runtime checks; research-only, no exam enablement"
                ),
                "records": rows,
            },
        )
    plan = load("wider-selection.json")
    if not (REPORT / "wider-files.json").exists():
        remote = RemoteZip(transfer, BASE + "WIDER_val.zip", 362752168)
        folder = LOCAL / "wider"
        folder.mkdir(exist_ok=True)

        def acquire(row):
            path = folder / (hashlib.sha256(row["id"].encode()).hexdigest()[:24] + ".jpg")
            if not path.exists():
                path.write_bytes(remote.read("WIDER_val/images/" + row["id"]))
            image = cv2.imread(str(path))
            if image is None:
                raise ValueError("Invalid publisher image")
            return {
                "id": row["id"],
                "path": path.relative_to(LOCAL).as_posix(),
                "sha256": sha(path),
                "shape": list(image.shape),
                "bytes": path.stat().st_size,
            }

        with concurrent.futures.ThreadPoolExecutor(4) as pool:
            files = list(pool.map(acquire, plan["records"]))
        save("wider-files.json", files)
    # Previously unopened subjects/series; no threshold/model work used these faces.
    if not (REPORT / "pointing-selection.json").exists():
        import re

        folder = LOCAL / "pointing04"
        folder.mkdir(exist_ok=True)
        rows = []
        with tarfile.open(DATA1 / "pointing04.tar.gz", "r:gz") as archive:
            for item in archive:
                match = re.search(r"person(\d{2})([12])\d{2}([+-]\d+)([+-]\d+)\.jpg$", item.name)
                if not match or int(match[1]) not in {5, 6, 7, 9, 10} or match[2] != "2":
                    continue
                name = item.name.rsplit("/", 1)[-1]
                path = folder / name
                path.write_bytes(archive.extractfile(item).read())
                rows.append(
                    {
                        "id": name,
                        "subject": int(match[1]),
                        "split": "development" if int(match[1]) in {5, 6} else "final",
                        "tilt": int(match[3]),
                        "pan": int(match[4]),
                        "path": path.relative_to(LOCAL).as_posix(),
                        "sha256": sha(path),
                    }
                )
        save(
            "pointing-selection.json",
            {
                "subjects_disjoint_from_v1": True,
                "development_subjects": [5, 6],
                "final_subjects": [7, 9, 10],
                "references": "same-person neutral; excluded from probes",
                "labels": "publisher nominal pan/tilt, not instrumented rotation; no roll labels",
                "source": "http://crowley-coutaz.fr/Head%20Pose%20Image%20Database.html",
                "records": rows,
            },
        )
    save(
        "preparation-transfer.json",
        {"bytes": transfer.charged, "maximum_bytes": transfer.maximum_bytes, "training": False},
    )
    transfer.client.close()
    print({"wider_images": len(plan["records"]), "bytes": transfer.charged}, flush=True)


if __name__ == "__main__":
    main()
