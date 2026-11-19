"""Development-only cause classification; preserve single-face security policy."""

import time
from collections import Counter

import cv2
import numpy as np
import torch
from optimization3 import OUT, ROOT, V2, checkpoint, read, save, sha

from neuroproctor_face.identity import SFaceEmbedding
from neuroproctor_face.scrfd import SCRFDDetector


def main():
    import pyarrow.parquet as parquet

    if (OUT / "verification-availability-development.json").exists():
        raise ValueError("Preserve completed cause diagnosis")
    previous = ROOT / "reports/optimization-pass-01"
    plan = read(previous / "verification-selection.json")
    rows = [r for r in plan["records"] if r["split"] == "development"]
    path = ROOT / ".local/optimization-pass-01/lfw.parquet"
    assert sha(path) == plan["source_sha256"]
    ids = {r["id"] for r in rows}
    data = {
        r["filename"]: r["image"]["bytes"]
        for r in parquet.read_table(path).to_pylist()
        if r["filename"] in ids
    }
    if torch.cuda.mem_get_info()[0] < 1024**3:
        raise RuntimeError("GPU busy")
    torch.cuda.set_per_process_memory_fraction(0.45)
    torch.set_num_threads(2)
    cv2.setNumThreads(2)
    detector = SCRFDDetector(V2 / "scrfd-10g.onnx", input_size=640, threshold=0.3)

    class Replay:
        faces = []

        def detect(self, _rgb):
            return self.faces

    replay = Replay()
    backend = SFaceEmbedding(ROOT / ".local/sface.onnx", replay)
    records = []
    try:
        for row in rows:
            blob = data[row["id"]]
            assert __import__("hashlib").sha256(blob).hexdigest() == row["sha256"]
            rgb = cv2.cvtColor(
                cv2.imdecode(np.frombuffer(blob, np.uint8), cv2.IMREAD_COLOR), cv2.COLOR_BGR2RGB
            )
            vector = None
            tick = time.perf_counter()
            try:
                replay.faces = detector.detect(rgb)
                if not replay.faces:
                    cause = "NO_FACE"
                elif len(replay.faces) != 1:
                    cause = "MULTIPLE_FACES_CORRECTLY_REFUSED"
                else:
                    vector = backend.embedding(rgb)
                    cause = "FEATURE_AVAILABLE"
            except ValueError as error:
                cause = "ALIGNMENT_OR_IMAGE_QUALITY_REFUSED"
                message = str(error)
            except (RuntimeError, cv2.error) as error:
                cause = "MODEL_RUNTIME_ERROR"
                message = str(error)
            finally:
                if vector is not None:
                    vector.fill(0)
            records.append(
                {
                    "id": row["id"],
                    "reference": row["reference"],
                    "cause": cause,
                    "faces": len(replay.faces),
                    "elapsed_ms": (time.perf_counter() - tick) * 1000,
                    "error": message
                    if cause in {"ALIGNMENT_OR_IMAGE_QUALITY_REFUSED", "MODEL_RUNTIME_ERROR"}
                    else None,
                }
            )
        counts = Counter(r["cause"] for r in records)
        save(
            "verification-availability-development.json",
            {
                "images": len(rows),
                "identities": 64,
                "causes": dict(counts),
                "records": records,
                "models_missing": False,
                "evaluation_inputs_missing": False,
                "download_failures": False,
                "parquet_sha256_verified": True,
                "embeddings_persisted": False,
                "security_policy_changed": False,
                "final_reinference": False,
                "decision": (
                    "Availability loss is classified without relaxing single-face "
                    "refusal; evaluate a new legitimate single-person cohort rather "
                    "than silently cropping or deleting old failures"
                ),
            },
        )
        checkpoint(
            {
                "id": "V03_DIAGNOSIS",
                "status": "COMPLETE",
                "causes": dict(counts),
                "evidence": "optimization-pass-03/verification-availability-development.json",
            },
            (
                "Use admitted BIWI canonical identity split and cached face "
                "detections for a frozen new verification study; retain original "
                "failed LFW evidence."
            ),
        )
        print(
            {
                "development_images": len(rows),
                "causes": dict(counts),
                "model_artifacts_missing": False,
            },
            flush=True,
        )
    finally:
        detector.close()


if __name__ == "__main__":
    main()
