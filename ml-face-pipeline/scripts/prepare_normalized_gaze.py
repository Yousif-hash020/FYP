"""Acquire calibration first; model weights only after geometry validation."""

import argparse

import httpx
from optimization2 import LOCAL, OUT, read, save, sha

from neuroproctor_face.benchmark_data import RemoteZip, Transfer


def calibration():
    transfer = Transfer(12 * 1024**2, 180, cache_directory=LOCAL / "transfer-cache")
    try:
        remote = RemoteZip(
            transfer, "https://datasets.d2.mpi-inf.mpg.de/MPIIGaze/MPIIFaceGaze.zip", 942343290
        )
        files = []
        for subject in ["p02", "p03"]:
            path = LOCAL / (subject + "-Camera.mat")
            if not path.exists():
                path.write_bytes(
                    remote.read(f"MPIIFaceGaze/{subject}/Calibration/Camera.mat", 256 * 1024)
                )
            files.append(
                {
                    "subject": subject,
                    "path": path.relative_to(LOCAL).as_posix(),
                    "sha256": sha(path),
                    "bytes": path.stat().st_size,
                }
            )
        save(
            "calibration-acquisition.json",
            {"files": files, "charged_bytes": transfer.charged, "development_only": True},
        )
        print({"camera_files": len(files), "bytes": transfer.charged}, flush=True)
    finally:
        transfer.client.close()


def weights():
    checks = read(OUT / "geometry-validation.json")
    if not checks["passed"]:
        raise ValueError("Validate normalization before downloading weights")
    meta = read(LOCAL / "gaze-meta.json")
    revision = meta["sha"]
    with httpx.Client(timeout=30, follow_redirects=True) as client:
        info = client.get(
            f"https://huggingface.co/api/models/hysts/ptgaze-eth-xgaze-resnet18/tree/{revision}"
        )
        info.raise_for_status()
        selected = next(r for r in info.json() if r["path"] == "model.safetensors")
        expected_size, expected_sha = selected["size"], selected["lfs"]["oid"]
        assert expected_size < 64 * 1024**2
        path = LOCAL / "eth-xgaze-resnet18.safetensors"
        charged = 0
        if not path.exists():
            with client.stream(
                "GET",
                f"https://huggingface.co/hysts/ptgaze-eth-xgaze-resnet18/resolve/{revision}/model.safetensors",
            ) as response:
                response.raise_for_status()
                with path.open("xb") as stream:
                    for block in response.iter_bytes(1024**2):
                        charged += len(block)
                        if charged > expected_size:
                            raise ValueError("Checkpoint exceeds declared size")
                        stream.write(block)
        assert path.stat().st_size == expected_size and sha(path) == expected_sha
        save(
            "gaze-artifact.json",
            {
                "model": "ptgaze ETH-XGaze ResNet18",
                "revision": revision,
                "path": path.relative_to(LOCAL).as_posix(),
                "bytes": expected_size,
                "sha256": expected_sha,
                "source": "https://huggingface.co/hysts/ptgaze-eth-xgaze-resnet18",
                "license": (
                    "MIT author's weights; ETH research-data terms require review, no "
                    "commercial clearance"
                ),
                "charged_bytes": charged,
                "code_revision": (LOCAL / "ptgaze-revision.txt").read_text().strip(),
                "application_enabled": False,
            },
        )
        print({"weight_bytes": expected_size, "sha256": expected_sha}, flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=["calibration", "weights"])
    {"calibration": calibration, "weights": weights}[parser.parse_args().action]()
