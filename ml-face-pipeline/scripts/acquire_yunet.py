"""Bounded official artifact acquisition; no framework or environment reinstall."""

import hashlib
import json
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parents[1]
REVISION = "48b10fa505aeb51fbd127fc60a5c660040e823b7"
MODEL_SHA = "8f2383e4dd3cfbb4553ea8718107fc0423210dc964f9f4280604804ed2552fa4"
LIMIT = 20 * 1024 * 1024


def main():
    target = ROOT / ".local"
    target.mkdir(exist_ok=True)
    receipt = []
    charged = 0
    with httpx.Client(timeout=30, follow_redirects=True) as client:

        def fetch(url, path, maximum, sha=None):
            nonlocal charged
            if path.exists():
                data = path.read_bytes()
            else:
                chunks = bytearray()
                with client.stream("GET", url) as response:
                    response.raise_for_status()
                    for chunk in response.iter_bytes():
                        charged += len(chunk)
                        if charged > LIMIT or len(chunks) + len(chunk) > maximum:
                            raise RuntimeError("Bounded facial acquisition exceeded its limit")
                        chunks.extend(chunk)
                data = bytes(chunks)
                if sha and hashlib.sha256(data).hexdigest() != sha:
                    raise ValueError("Official artifact hash mismatch")
                path.write_bytes(data)
            actual = hashlib.sha256(data).hexdigest()
            if sha and actual != sha:
                raise ValueError("Cached artifact hash mismatch")
            receipt.append(
                {
                    "url": url,
                    "local": path.relative_to(ROOT).as_posix(),
                    "bytes": len(data),
                    "sha256": actual,
                }
            )
            return data

        url = f"https://media.githubusercontent.com/media/opencv/opencv_zoo/{REVISION}/models/face_detection_yunet/face_detection_yunet_2023mar.onnx"
        fetch(url, target / "yunet.onnx", 240_000, MODEL_SHA)
        for name in ("LICENSE", "README.md", "yunet.py"):
            fetch(
                f"https://raw.githubusercontent.com/opencv/opencv_zoo/{REVISION}/models/face_detection_yunet/{name}",
                target / ("yunet-" + name),
                32_768,
            )
    (ROOT / "reports/acquisition.json").write_text(
        json.dumps(
            {
                "download_limit_bytes": LIMIT,
                "charged_bytes": charged,
                "artifacts": receipt,
                "shared_environment_changed": False,
                "training": False,
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    print(json.dumps({"downloaded_bytes": charged, "artifacts": len(receipt)}))


if __name__ == "__main__":
    main()
