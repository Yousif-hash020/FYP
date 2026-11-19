"""Two scoped official research checkpoints, bounded to 48 MiB and 120 seconds.

No package, driver or shared runtime changes; qualification remains separate.
"""

import argparse
import ast
import hashlib
import json
import time

import httpx
from bootstrap import ROOT

CV_REV = "48b10fa505aeb51fbd127fc60a5c660040e823b7"
PAD_REV = "b6d5f04ad78778917853b25c778acef6d5626d15"


def main(include_sface=False):
    started, charged, records = time.monotonic(), 0, []
    with httpx.Client(timeout=15, follow_redirects=True) as client:

        def fetch(url, path, expected_size, sha256=None, git_blob=None):
            nonlocal charged
            if path.exists():
                data = path.read_bytes()
            else:
                value = bytearray()
                with client.stream("GET", url) as response:
                    response.raise_for_status()
                    for block in response.iter_bytes(65536):
                        charged += len(block)
                        if (
                            charged > 48 * 1024 * 1024
                            or time.monotonic() - started > 120
                            or len(value) + len(block) > expected_size
                        ):
                            raise RuntimeError("Optional acquisition limit reached")
                        value.extend(block)
                data = bytes(value)
            sha = hashlib.sha256(data).hexdigest()
            if expected_size != len(data) or (sha256 and sha != sha256):
                raise ValueError("Pinned optional model mismatch")
            if (
                git_blob
                and hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest()
                != git_blob
            ):
                raise ValueError("Pinned Git blob mismatch")
            path.write_bytes(data)
            records.append(
                {
                    "url": url,
                    "path": path.relative_to(ROOT).as_posix(),
                    "bytes": len(data),
                    "sha256": sha,
                    "git_blob": git_blob,
                }
            )

        if include_sface:
            fetch(
                f"https://media.githubusercontent.com/media/opencv/opencv_zoo/{CV_REV}/models/face_recognition_sface/face_recognition_sface_2021dec.onnx",
                ROOT / ".local/sface.onnx",
                38696353,
                "0ba9fbfa01b5270c96627c4ef784da859931e02f04419c829e83484087c34e79",
            )
        fetch(
            f"https://raw.githubusercontent.com/minivision-ai/Silent-Face-Anti-Spoofing/{PAD_REV}/resources/anti_spoof_models/2.7_80x80_MiniFASNetV2.pth",
            ROOT / ".local/minifas-v2.pth",
            1849453,
            git_blob="47c4af2023fb072c0f5b0e0ade4824053a0558e1",
        )
        source = (ROOT / ".local/pad-src_model_lib_MiniFASNet.py").read_bytes()
        if (
            hashlib.sha256(source).hexdigest()
            != "e498c4ec5e1ddfaba62b941a126c19d65aa564999f3309661fe43ee8bf38acd7"
        ):
            raise ValueError("PAD architecture source changed")
        tree = ast.parse(source)
        for node in ast.walk(tree):
            if isinstance(node, (ast.Import, ast.ImportFrom)):
                modules = (
                    [n.name for n in node.names] if isinstance(node, ast.Import) else [node.module]
                )
                if not all(m == "torch" or m.startswith("torch.") for m in modules):
                    raise ValueError("Unexpected import in reviewed PAD architecture")
            if isinstance(node, ast.Name) and node.id in {
                "open",
                "exec",
                "eval",
                "compile",
                "__import__",
            }:
                raise ValueError("Unexpected executable operation")
        third = ROOT / "src/neuroproctor_face/third_party"
        third.mkdir(exist_ok=True)
        (third / "__init__.py").write_text("", encoding="utf-8")
        (third / "minifas.py").write_bytes(source)
        (third / "MINIFAS_LICENSE").write_bytes((ROOT / ".local/pad-LICENSE").read_bytes())
        for name in ("LICENSE", "README.md") if include_sface else ():
            response = client.get(
                f"https://raw.githubusercontent.com/opencv/opencv_zoo/{CV_REV}/models/face_recognition_sface/{name}"
            )
            response.raise_for_status()
            (ROOT / ".local" / ("sface-" + name)).write_bytes(response.content)
    (ROOT / "reports/optional-acquisition.json").write_text(
        json.dumps(
            {
                "charged_bytes": charged,
                "artifacts": records,
                "frameworks_installed": False,
                "qualification": "NOT_ACCEPTED",
                "wall_seconds": time.monotonic() - started,
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    print(json.dumps({"downloaded_bytes": charged, "artifacts": len(records)}))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--include-sface", action="store_true")
    main(parser.parse_args().include_sface)
