"""Export only reviewed SeaweedFS runtime source from an operator-owned sparse clone."""

import argparse
import hashlib
import io
import json
import re
import shutil
import subprocess
import tarfile
from pathlib import Path, PurePosixPath
from uuid import uuid4

COMMIT = "530be3e37337488ecc34d58441e0bc476e121c93"


def prepare(source: Path, output: Path) -> None:
    git = shutil.which("git")
    if git is None:
        raise RuntimeError("Git is required for reviewed source verification")
    revision = subprocess.check_output(  # noqa: S603 -- fixed read-only command, no shell
        [git, "-C", str(source), "rev-parse", "HEAD"], text=True
    ).strip()
    if revision != COMMIT:
        raise RuntimeError("Storage source is not the reviewed upstream 4.48 commit")
    listing = subprocess.check_output(  # noqa: S603 -- fixed read-only command, no shell
        [
            git,
            "-C",
            str(source),
            "ls-tree",
            "-rz",
            "HEAD",
            "weed",
            "telemetry",
            "go.mod",
            "go.sum",
            "LICENSE",
        ]
    )
    output.mkdir(parents=True, exist_ok=True)
    count = 0
    temporary = output / f".source-{uuid4().hex}.tar"
    with tarfile.open(temporary, "w", format=tarfile.PAX_FORMAT) as archive:
        for record in sorted(listing.split(b"\0")):
            if not record:
                continue
            metadata, raw_name = record.split(b"\t", 1)
            mode, kind, expected = metadata.decode().split()
            name = raw_name.decode("utf-8")
            path = PurePosixPath(name)
            if (
                path.is_absolute()
                or ".." in path.parts
                or kind != "blob"
                or mode not in {"100644", "100755"}
            ):
                raise RuntimeError("Unexpected source entry")
            data = (source / name).read_bytes()
            # Canonicalize only Git-for-Windows checkout newline conversion;
            # the expected object hash remains the immutable upstream hash.
            for candidate in (data, data.replace(b"\r\n", b"\n")):
                digest = hashlib.sha1(
                    b"blob " + str(len(candidate)).encode() + b"\0" + candidate,
                    usedforsecurity=False,
                ).hexdigest()
                if digest == expected:
                    data = candidate
                    break
            else:
                raise RuntimeError(f"Modified or incomplete storage source: {name}")
            if name.endswith(".go") and not name.endswith("_test.go"):
                imports = re.findall(rb'"github.com/seaweedfs/seaweedfs/([^"\s]+)"', data)
                if any(value.split(b"/", 1)[0] not in {b"weed", b"telemetry"} for value in imports):
                    raise RuntimeError(
                        "Runtime import requires an additional reviewed source directory"
                    )
            item = tarfile.TarInfo(name)
            item.size, item.mode, item.mtime = len(data), int(mode, 8) & 0o777, 0
            archive.addfile(item, io.BytesIO(data))
            count += 1
    temporary.replace(output / "source.tar")
    archive_path = output / "source.tar"
    with archive_path.open("rb") as stream:
        archive_hash = hashlib.file_digest(stream, "sha256").hexdigest()
    result = {
        "upstream_commit": revision,
        "entries": count,
        "bytes": archive_path.stat().st_size,
        "sha256": archive_hash,
        "scope": (
            "weed and telemetry runtime source plus go.mod, go.sum and LICENSE; "
            "unrelated root test binary excluded"
        ),
    }
    (output / "source-manifest.json").write_text(
        json.dumps(result, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps(result))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    prepare(args.source.resolve(), args.output.resolve())
