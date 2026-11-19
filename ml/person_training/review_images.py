"""Render person development review evidence; never manufacture review decisions."""

import argparse
import json
from pathlib import Path

from PIL import Image, ImageDraw, ImageOps

from phone_training.data import canonical_hash, digest, safe_path
from phone_training.review_set import compile_decisions  # noqa: F401


def render(root, records_path, output):
    records = json.loads(records_path.read_text(encoding="utf-8"))
    if output.exists() or not 1 <= len(records) <= 256:
        raise ValueError("Preserve review revisions; expected a bounded acquired cohort")
    if len({r["id"] for r in records}) != len(records) or any(
        r["split"] not in ("train", "validation") for r in records
    ):
        raise ValueError("Duplicate or held-out review images forbidden")
    output.mkdir(parents=True)
    pages = []
    for begin in range(0, len(records), 12):
        canvas = Image.new("RGB", (1440, 1360), "white")
        draw = ImageDraw.Draw(canvas)
        entries = []
        for offset, row in enumerate(records[begin : begin + 12]):
            index = begin + offset
            x, y = offset % 3 * 480, offset // 3 * 340
            path = safe_path(root, row["relative_path"])
            if digest(path) != row["sha256"]:
                raise ValueError("Review image bytes changed")
            with Image.open(path) as opened:
                thumb = ImageOps.contain(opened.convert("RGB"), (470, 295))
                canvas.paste(thumb, (x, y + 42))
            draw.text((x + 3, y + 3), f"{index}: {row['split']} {row['id']}", fill="black")
            draw.text(
                (x + 3, y + 20),
                f"Annotated person boxes: {len(row['boxes'])}; review PENDING",
                fill="black",
            )
            for left, top, right, bottom in row["boxes"]:
                draw.rectangle(
                    (
                        x + left * thumb.width,
                        y + 42 + top * thumb.height,
                        x + right * thumb.width,
                        y + 42 + bottom * thumb.height,
                    ),
                    outline="red",
                    width=2,
                )
            entries.append(
                {
                    "index": index,
                    "id": row["id"],
                    "relative_path": row["relative_path"],
                    "binding": canonical_hash({k: row[k] for k in ("sha256", "presence", "boxes")}),
                }
            )
        filename = f"page-{len(pages):02}.jpg"
        canvas.save(output / filename, quality=92)
        pages.append(
            {
                "page": len(pages),
                "file": filename,
                "sha256": digest(output / filename),
                "entries": entries,
            }
        )
    review_index = {
        "records_sha256": digest(records_path),
        "pages": pages,
        "label": "person",
        "review_scope": "TRAINING_DEVELOPMENT_ONLY",
        "independent": False,
        "operator_review_performed": False,
        "source_license_verification": "NOT_VERIFIED",
        "model_use_admitted": False,
    }
    (output / "index.json").write_text(json.dumps(review_index, indent=2), encoding="utf-8")
    return {
        "pages": len(pages),
        "samples": len(records),
        "index_sha256": digest(output / "index.json"),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--records", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(render(args.root, args.records, args.output)))


if __name__ == "__main__":
    main()
