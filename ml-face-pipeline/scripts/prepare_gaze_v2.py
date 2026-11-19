"""Freeze fresh v2 subjects before any gaze candidate predictions."""

import concurrent.futures
import hashlib
import json

from bootstrap import ROOT

from neuroproctor_face.benchmark_data import RemoteZip, Transfer


def main():
    local, report = ROOT / ".local/independent-v2", ROOT / "reports/independent-v2"
    if (report / "mpiiface-selection.json").exists():
        raise ValueError("Preserve fresh gaze selection")
    transfer = Transfer(48 * 1024**2, 600, cache_directory=local / "transfer-cache")
    result = {"status": "PENDING"}
    try:
        url = "https://datasets.d2.mpi-inf.mpg.de/MPIIGaze/MPIIFaceGaze.zip"
        remote = RemoteZip(transfer, url, 942343290)
        (report / "mpiiface-archive-index.json").write_text(
            json.dumps(
                [
                    {"name": k, "bytes": v.file_size}
                    for k, v in remote.entries.items()
                    if k.endswith(".txt") or k.endswith(".mat")
                ],
                indent=2,
            ),
            encoding="utf-8",
        )
        records = []
        for subject in ["p02", "p03", "p04", "p05", "p06"]:
            candidates = [name for name in remote.entries if name.endswith("/" + subject + ".txt")]
            if len(candidates) != 1:
                raise ValueError("Publisher gaze annotation file not uniquely resolved")
            name = candidates[0]
            text = remote.read(name, 4 * 1024**2).decode()
            prefix = name.rsplit("/", 1)[0] + "/"
            rows = []
            for line in text.splitlines():
                values = line.split()
                if len(values) != 28:
                    raise ValueError("Expected publisher path plus 27 annotation fields")
                image = prefix + values[0]
                if image not in remote.entries:
                    raise ValueError("Gaze image/annotation correspondence failed")
                numbers = [float(value) for value in values[1:27]]
                rows.append(
                    {
                        "id": image,
                        "subject": subject,
                        "session": values[0].split("/")[0],
                        "gaze_screen_xy": numbers[:2],
                        "human_reviewed_six_landmarks_xy": numbers[2:14],
                        "face_center_camera_xyz": numbers[20:23],
                        "target_camera_xyz": numbers[23:26],
                        "split": "development" if subject in {"p02", "p03"} else "final",
                    }
                )
            rows.sort(
                key=lambda row: hashlib.sha256(("np-gaze-2" + row["id"]).encode()).hexdigest()
            )
            records.extend(rows[:30])
        plan = {
            "dataset": "MPIIFACEGAZE_PUBLISHER_SUBSET",
            "source": url,
            "publisher_terms": "CC-BY-NC-SA-4.0; noncommercial scientific purposes with citation",
            "publisher_description": "https://www.collaborative-ai.org/research/datasets/MPIIFaceGaze/",
            "selection_before_predictions": True,
            "subject_disjoint": True,
            "training_performed": False,
            "records": records,
            "direction_protocol": (
                "camera-axis atan2 target-minus-face-center: horizontal >=10 "
                "deg left/right priority, then vertical >=10 deg up/down, els"
                "e CENTER; positive x RIGHT, positive y DOWN"
            ),
            "limitations": [
                (
                    "Nominal fixation/camera-calibration labels, not screen-locat"
                    "ion prediction acceptance"
                ),
                (
                    "Head-pose estimates in publisher records are not independent"
                    " head-angle ground truth and are not used"
                ),
                "No trustworthy blink/glasses labels in selected annotation format",
                (
                    "Historical pretrained landmark training image overlap cannot"
                    " be exhaustively ruled out"
                ),
            ],
        }
        frozen = report / "mpiiface-selection.json"
        if frozen.exists() and json.loads(frozen.read_text()) != plan:
            raise ValueError("Refuse to alter frozen gaze subset")
        frozen.write_text(json.dumps(plan, indent=2) + "\n", encoding="utf-8")
        folder = local / "mpiiface"
        folder.mkdir(exist_ok=True)

        def acquire(row):
            path = folder / (hashlib.sha256(row["id"].encode()).hexdigest()[:24] + ".jpg")
            if not path.exists():
                path.write_bytes(remote.read(row["id"]))
            return {
                "id": row["id"],
                "path": path.relative_to(local).as_posix(),
                "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
                "bytes": path.stat().st_size,
            }

        with concurrent.futures.ThreadPoolExecutor(4) as pool:
            files = list(pool.map(acquire, records))
        (report / "mpiiface-files.json").write_text(
            json.dumps(files, indent=2) + "\n", encoding="utf-8"
        )
        result.update(
            status="ACQUIRED",
            samples=len(files),
            selection_sha256=hashlib.sha256(frozen.read_bytes()).hexdigest(),
        )
    except Exception as error:
        result.update(status="FAILED", error=type(error).__name__ + ": " + str(error))
    finally:
        result["charged_bytes"] = transfer.charged
        (report / "mpiiface-acquisition.json").write_text(
            json.dumps(result, indent=2) + "\n", encoding="utf-8"
        )
        print(json.dumps(result), flush=True)
        transfer.client.close()


if __name__ == "__main__":
    main()
