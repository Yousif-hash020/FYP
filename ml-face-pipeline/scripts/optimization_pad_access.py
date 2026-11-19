"""Inspect publisher-linked public NUAA archive, without redistributing its URL."""

import json
import re
from urllib.parse import urlencode

import httpx
from optimization_head import LOCAL, save

from neuroproctor_face.benchmark_data import RemoteZip, Transfer


def main():
    # Ordinary public Drive download confirmation; no credentials or access bypass.
    html = (LOCAL / "pad-access.html").read_text(encoding="utf-8")
    params = dict(re.findall(r'type="hidden" name="([^"]+)" value="([^"]+)"', html))
    assert params.get("export") == "download" and params.get("confirm") == "t"
    url = "https://drive.usercontent.google.com/download?" + urlencode(params)
    with httpx.Client(timeout=20, follow_redirects=True) as client:
        with client.stream(
            "GET", url, headers={"Range": "bytes=0-0", "Accept-Encoding": "identity"}
        ) as response:
            probe = {
                "status": response.status_code,
                "type": response.headers.get("content-type"),
                "range": response.headers.get("content-range"),
            }
            if response.status_code != 206:
                save(
                    "pad-access.json",
                    {**probe, "archive_not_downloaded": True, "criteria_approved": False},
                )
                print(probe, flush=True)
                return
            size = int(response.headers["content-range"].split("/")[-1])
    transfer = Transfer(12 * 1024**2, 180, cache_directory=LOCAL / "pad-transfer-cache")
    try:
        archive = RemoteZip(transfer, url, size)
        rows = [{"name": name, "size": info.file_size} for name, info in archive.entries.items()]
        (LOCAL / "pad-archive-index.json").write_text(json.dumps(rows, indent=2), encoding="utf-8")
        for name, info in archive.entries.items():
            if name.lower().endswith((".txt", ".md")) and info.file_size < 256 * 1024:
                data = archive.read(name, maximum=256 * 1024)
                (LOCAL / ("pad-" + name.replace("/", "_").replace("\\", "_"))).write_bytes(data)
        (LOCAL / "pad-source-private.json").write_text(
            json.dumps({"url": url, "size": size}), encoding="utf-8"
        )
        save(
            "pad-access.json",
            {
                **probe,
                "archive_bytes": size,
                "members": len(rows),
                "charged_bytes": transfer.charged,
                "terms": "Research only, noncommercial; no data/link redistribution",
                "criteria_approved": False,
                "archive_index_local_only": True,
            },
        )
        print(
            {"archive_bytes": size, "members": len(rows), "charged_bytes": transfer.charged},
            flush=True,
        )
    finally:
        transfer.client.close()


if __name__ == "__main__":
    main()
