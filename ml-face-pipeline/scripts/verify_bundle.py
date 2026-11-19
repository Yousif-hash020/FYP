"""Seal/verify only this owned source handoff; never implies model acceptance."""

import argparse
import hashlib
import json
import zipfile

from bootstrap import ROOT

IGNORED = {".local", ".venv", "__pycache__", ".ruff_cache", "build", "dist"}
MANIFEST = ROOT / "handover/source-checksums.json"


def source_paths():
    return sorted(
        p
        for p in ROOT.rglob("*")
        if p.is_file()
        and p != MANIFEST
        and not any(
            part in IGNORED or part.endswith(".egg-info") for part in p.relative_to(ROOT).parts
        )
    )


def main(seal=False):
    if seal:
        records = {
            p.relative_to(ROOT).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in source_paths()
        }
        MANIFEST.write_text(
            json.dumps({"algorithm": "SHA256", "self_excluded": True, "files": records}, indent=2)
            + "\n",
            encoding="utf-8",
        )
    records = json.loads(MANIFEST.read_text(encoding="utf-8"))["files"]
    for relative, expected in records.items():
        path = (ROOT / relative).resolve()
        if not path.is_relative_to(ROOT) or not path.is_file():
            raise ValueError("Missing or escaping source manifest path")
        if hashlib.sha256(path.read_bytes()).hexdigest() != expected:
            raise ValueError("Source checksum mismatch: " + relative)
    if {p.relative_to(ROOT).as_posix() for p in source_paths()} != set(records):
        raise ValueError("Owned deliverable file set changed")
    artifacts = json.loads((ROOT / "model_cards/artifacts.json").read_text(encoding="utf-8"))
    checked = 0
    for model in artifacts["artifacts"]:
        if model.get("present_and_executed") or model["id"] == "yunet-export-v2":
            data = (ROOT / model["path"]).read_bytes()
            if hashlib.sha256(data).hexdigest() != model["sha256"]:
                raise ValueError("Local model mismatch: " + model["id"])
            checked += 1
    package = json.loads((ROOT / "reports/package-build.json").read_text(encoding="utf-8"))
    wheel = ROOT / package["path"]
    if hashlib.sha256(wheel.read_bytes()).hexdigest() != package["sha256"]:
        raise ValueError("Built wheel mismatch")
    with zipfile.ZipFile(wheel) as archive:
        for entry in archive.namelist():
            if entry.startswith("neuroproctor_face/"):
                if archive.read(entry) != (ROOT / "src" / entry).read_bytes():
                    raise ValueError("Wheel source changed: " + entry)
    protected = json.loads((ROOT / "reports/ownership-baseline.json").read_text(encoding="utf-8"))
    changed = [
        relative
        for relative, expected in protected["protected_files"].items()
        if hashlib.sha256((ROOT.parent / relative).read_bytes()).hexdigest() != expected
    ]
    # Owner changes may be legitimate concurrent work; report, never restore them.
    print(
        json.dumps(
            {
                "source_files_verified": len(records),
                "local_models_verified": checked,
                "wheel_source_matches": True,
                "protected_owner_changes": changed,
                "model_qualification_implied": False,
                "git_writes": False,
            }
        )
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--seal", action="store_true", help="Explicitly regenerate owned checksums")
    main(parser.parse_args().seal)
