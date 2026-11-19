"""Render fixed development-image review sheets and bind explicit operator decisions.

This is annotation preparation, not independent model evaluation. Test images are
excluded from rendering and review compilation.
"""

import argparse
import json
from pathlib import Path

from PIL import Image, ImageDraw, ImageOps

from phone_training.data import canonical_hash, digest, safe_path


def render(root: Path, records_path: Path, output: Path):
    records = json.loads(records_path.read_text(encoding="utf-8"))
    if output.exists():
        raise ValueError("Review sheets already exist; preserve their bindings")
    if any(r["split"] not in ("train", "validation") for r in records):
        raise ValueError("Do not render the held-out test")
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
            label = "PHONE" if row["presence"] else "NEGATIVE"
            draw.text((x + 3, y + 3), f"{index}: {label} {row['split']} {row['id']}", fill="black")
            draw.text((x + 3, y + 20), f"Publisher boxes: {len(row['boxes'])}", fill="black")
            for box in row["boxes"]:
                draw.rectangle(
                    (
                        x + box[0] * thumb.width,
                        y + 42 + box[1] * thumb.height,
                        x + box[2] * thumb.width,
                        y + 42 + box[3] * thumb.height,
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
        name = f"page-{len(pages):02}.jpg"
        canvas.save(output / name, quality=92)
        pages.append(
            {"page": len(pages), "file": name, "sha256": digest(output / name), "entries": entries}
        )
    index = {
        "records_sha256": digest(records_path),
        "pages": pages,
        "review_scope": "TRAINING_DEVELOPMENT_ONLY",
        "independent": False,
    }
    (output / "index.json").write_text(json.dumps(index, indent=2), encoding="utf-8")
    return {
        "pages": len(pages),
        "samples": len(records),
        "index_sha256": digest(output / "index.json"),
    }


def compile_decisions(pages: Path, decisions: Path):
    index_path = pages / "index.json"
    index = json.loads(index_path.read_text(encoding="utf-8"))
    supplied = json.loads(decisions.read_text(encoding="utf-8"))
    if supplied["review_index_sha256"] != digest(index_path):
        raise ValueError("Review decisions do not match rendered pages")
    reviewed = {r["page"]: r for r in supplied["pages"]}
    if len(reviewed) != len(supplied["pages"]) or set(reviewed) != {
        p["page"] for p in index["pages"]
    }:
        raise ValueError("Every review page needs exactly one explicit decision")
    result = []
    for page in index["pages"]:
        if digest(pages / page["file"]) != page["sha256"]:
            raise ValueError("Rendered review evidence changed")
        decision = reviewed[page["page"]]
        if not decision.get("reviewer") or decision.get("reviewed") is not True:
            raise ValueError("Explicit operator page review is required")
        exclusions = decision.get("quarantine", {})
        valid_indices = {str(e["index"]) for e in page["entries"]}
        if not set(exclusions).issubset(valid_indices):
            raise ValueError("Quarantine index not present on this page")
        for entry in page["entries"]:
            reason = exclusions.get(str(entry["index"]))
            result.append(
                {
                    "id": entry["id"],
                    "sample_label_binding": entry["binding"],
                    "decision": "QUARANTINE" if reason else "APPROVE",
                    "reason": reason,
                    "reviewer": decision["reviewer"],
                    "scope": "TRAINING_DEVELOPMENT_ONLY",
                    "page_sha256": page["sha256"],
                }
            )
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--records", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(render(args.root, args.records, args.output), indent=2))
