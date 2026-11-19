"""Admit completed development downloads while final acquisitions continue."""

import cv2
from optimization3 import LOCAL, OUT, read, save, sha
from prepare_biwi_resume import key


def main():
    selected = [
        r for r in read(OUT / "biwi-selection.json")["records"] if r["split"] == "development"
    ]
    expected = {
        r["name"]: r["bytes"]
        for name in ["BK-1.zip-index.json", "BK-2.zip-index.json"]
        for r in read(LOCAL / name)
    }
    ready = []
    for row in selected:
        member = row["pose"].replace("_pose.txt", "_rgb.png")
        path = LOCAL / "biwi" / (key(member)[:24] + ".png")
        if path.is_file() and path.stat().st_size == expected[member]:
            ready.append((row, path))
    if len(ready) != len(selected):
        print({"development_images_ready": len(ready), "required": len(selected)}, flush=True)
        return
    files = []
    for row, path in ready:
        rgb = cv2.imread(str(path))
        assert rgb is not None and rgb.shape == (480, 640, 3)
        files.append(
            {
                "id": row["pose"],
                "path": path.relative_to(LOCAL).as_posix(),
                "sha256": sha(path),
                "bytes": path.stat().st_size,
            }
        )
    save("biwi-development-files.json", files)
    print(
        {"development_admitted": len(files), "final_neural_evaluation_started": False}, flush=True
    )


if __name__ == "__main__":
    main()
