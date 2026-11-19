"""Create a validation error ledger/contact sheet, without opening the held-out test."""

import argparse
import json
from pathlib import Path

from PIL import Image, ImageDraw, ImageOps

from phone_training.metrics import iou


def analyze(root: Path, dataset: Path, validation: Path, output: Path):
    sources = {r["id"]: r for r in json.loads(dataset.read_text(encoding="utf-8"))["samples"]}
    report = json.loads(validation.read_text(encoding="utf-8"))
    samples = report["samples"]
    canvas = Image.new("RGB", (1000, ((len(samples) + 3) // 4) * 300), "white")
    draw = ImageDraw.Draw(canvas)
    summary = []
    for index, row in enumerate(samples):
        source = sources[row["id"]]
        if source["split"] != "validation":
            raise ValueError("This analysis must not inspect held-out test images")
        x, y = index % 4 * 250, index // 4 * 300
        with Image.open(root / source["relative_path"]) as opened:
            image = opened.convert("RGB")
            thumb = ImageOps.contain(image, (240, 250))
            canvas.paste(thumb, (x, y + 30))
            scale_x, scale_y = thumb.width / image.width, thumb.height / image.height
        matched = set()
        tp, fp = 0, 0
        predictions = sorted(
            (p for p in row["predictions"] if p["score"] >= report["metrics"]["score_threshold"]),
            key=lambda p: -p["score"],
        )
        for prediction in predictions:
            options = [
                (iou(prediction["box"], box), j)
                for j, box in enumerate(row["boxes"])
                if j not in matched
            ]
            overlap, truth_index = max(options, default=(0, -1))
            if overlap >= report["metrics"]["iou_threshold"]:
                matched.add(truth_index)
                tp += 1
            else:
                fp += 1
        fn = len(row["boxes"]) - tp
        draw.text((x + 3, y + 4), f"{index}: TP={tp} FP={fp} FN={fn}", fill="black")
        for box in row["boxes"]:
            draw.rectangle(
                (
                    x + box[0] * scale_x,
                    y + 30 + box[1] * scale_y,
                    x + box[2] * scale_x,
                    y + 30 + box[3] * scale_y,
                ),
                outline="green",
                width=3,
            )
        for prediction in predictions:
            box = prediction["box"]
            draw.rectangle(
                (
                    x + box[0] * scale_x,
                    y + 30 + box[1] * scale_y,
                    x + box[2] * scale_x,
                    y + 30 + box[3] * scale_y,
                ),
                outline="red",
                width=2,
            )
        summary.append({"index": index, "sample_id": row["id"], "tp": tp, "fp": fp, "fn": fn})
    output.parent.mkdir(parents=True, exist_ok=True)
    output.with_suffix(".jpg").parent.mkdir(parents=True, exist_ok=True)
    canvas.save(output.with_suffix(".jpg"), quality=90)
    ledger = {
        "scope": "VALIDATION_ONLY_NOT_INDEPENDENT_TEST",
        "samples": summary,
        "metrics": report["metrics"],
        "legend": "green=publisher boxes; red=predictions",
    }
    output.with_suffix(".json").write_text(json.dumps(ledger, indent=2), encoding="utf-8")
    return ledger


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--dataset", type=Path, required=True)
    parser.add_argument("--validation", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(analyze(args.root, args.dataset, args.validation, args.output), indent=2))
