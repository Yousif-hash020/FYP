"""One preregistered new WIDER cohort; no test-driven threshold selection."""

import argparse
import concurrent.futures
import hashlib
import io
import zipfile
from collections import defaultdict

from optimization_head import LOCAL, OUT, ROOT, V2, read, save

from neuroproctor_face.benchmark_data import RemoteZip, Transfer
from neuroproctor_face.scrfd import SCRFDDetector


def prepare():
    if (OUT / "wider-selection.json").exists():
        raise ValueError("Preserve frozen new cohort")
    v1 = read(ROOT / "reports/independent-v1/wider-selection.json")
    v2 = read(ROOT / "reports/independent-v2/wider-selection.json")
    previous = {r["id"] for p in [v1, v2] for r in p["records"]}
    dev = {r["group"] for r in v2["records"] if r["split"] == "development"}
    path = ROOT / ".local/independent-v1/wider_face_split.zip"
    with zipfile.ZipFile(io.BytesIO(path.read_bytes())) as z:
        lines = iter(z.read("wider_face_split/wider_face_val_bbx_gt.txt").decode().splitlines())
    groups = defaultdict(list)
    for name in lines:
        n = int(next(lines))
        boxes = [list(map(int, next(lines).split())) for _ in range(max(1, n))]
        group = name.split("/")[0]
        if name not in previous and group not in dev:
            groups[group].append(
                {
                    "id": name,
                    "group": group,
                    "split": "final",
                    "boxes_xywh_attributes": boxes if n else [],
                }
            )
    rows = []
    for group in sorted(groups):
        rows.extend(
            sorted(
                groups[group],
                key=lambda r: hashlib.sha256(("np-optimization1" + r["id"]).encode()).hexdigest(),
            )[:8]
        )
    assert len(rows) == 392
    selected = read(OUT / "face-score-development.json")
    save(
        "face-choice.json",
        {
            "configuration": {"model": "scrfd", "input_size": 960, "maximum_detections": 512},
            "threshold": selected["chosen"]["score_threshold"],
            "development_f1": selected["chosen"]["f1"],
            "selection": "fixed development score grid; tiled correction rejected",
            "frozen_before_new_final": True,
        },
    )
    save(
        "wider-selection.json",
        {
            "records": rows,
            "prior_v1_v2_images_excluded": True,
            "development_event_groups_excluded": True,
            "fixed_size_before_inference": 392,
            "gate": {"F1": 0.8, "event_cluster_bootstrap95_lower": 0.8},
            "baseline_control_threshold": 0.3,
            "pretraining_caveat": (
                "publisher WIDER validation may have influenced model authors; "
                "locally fresh, event identities unknown"
            ),
            "license": "publisher CC BY-NC-ND4, internal noncommercial research, no redistribution",
        },
    )
    transfer = Transfer(128 * 1024**2, 1200, cache_directory=LOCAL / "face-transfer-cache")
    url = "https://huggingface.co/datasets/CUHK-CSE/wider_face/resolve/db171f1b7fedf4d3453e81297ff02f9915356d19/data/WIDER_val.zip"
    remote = RemoteZip(transfer, url, 362752168)
    folder = LOCAL / "wider"
    folder.mkdir(exist_ok=True)

    def acquire(row):
        p = folder / (hashlib.sha256(row["id"].encode()).hexdigest()[:24] + ".jpg")
        if not p.exists():
            p.write_bytes(remote.read("WIDER_val/images/" + row["id"]))
        return {
            "id": row["id"],
            "path": p.relative_to(LOCAL).as_posix(),
            "sha256": hashlib.sha256(p.read_bytes()).hexdigest(),
            "bytes": p.stat().st_size,
        }

    with concurrent.futures.ThreadPoolExecutor(4) as pool:
        files = list(pool.map(acquire, rows))
    save("wider-files.json", files)
    save(
        "face-acquisition.json",
        {
            "charged_bytes": transfer.charged,
            "maximum_bytes": transfer.maximum_bytes,
            "images": len(files),
        },
    )
    transfer.client.close()
    print({"prepared": len(files), "bytes": transfer.charged}, flush=True)


def evaluate():
    import evaluate_face_v2 as evaluator

    evaluator.REPORT, evaluator.LOCAL = OUT, LOCAL
    evaluator.save = save
    evaluator.load = lambda name: read(OUT / name)

    def create(config, threshold=0.05):
        config = dict(config)
        config.pop("model")
        return SCRFDDetector(V2 / "scrfd-10g.onnx", threshold=threshold, **config)

    evaluator.create = create
    evaluator.main("final")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=["prepare", "evaluate"])
    {"prepare": prepare, "evaluate": evaluate}[parser.parse_args().action]()
