"""Append-only evidence helpers for the checkpoint-resume experiment pass."""

import hashlib
import json

from bootstrap import ROOT

OUT = ROOT / "reports/optimization-pass-02"
LOCAL = ROOT / ".local/optimization-pass-02"
V2 = ROOT / ".local/independent-v2"


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def save(name, data):
    path = OUT / name
    if path.exists():
        raise ValueError("Preserve pass02 evidence: " + name)
    path.write_text(json.dumps(data, indent=2, allow_nan=False) + "\n", encoding="utf-8")


def initialize():
    OUT.mkdir(exist_ok=True)
    LOCAL.mkdir(exist_ok=True)
    if (OUT / "baseline.json").exists():
        raise ValueError("Resume existing pass; do not reinitialize")
    protected = {}
    for folder in ["independent-v1", "independent-v2", "optimization-pass-01"]:
        protected.update(
            {
                p.relative_to(ROOT).as_posix(): sha(p)
                for p in (ROOT / "reports" / folder).rglob("*")
                if p.is_file()
            }
        )
    save("baseline.json", {"protected_evidence": protected, "version": "0.3.0", "tests": 116})
    source = (
        ROOT.parent.parent.parent
        / ".codex/attachments/032e94c5-bbf7-4cca-ab83-aeec0ce82276/Pasted text.txt"
    )
    # Attachment path is supplied explicitly by the user; source is read-only.
    if source.is_file():
        (LOCAL / "resume-request.txt").write_bytes(source.read_bytes())
    progress = read(ROOT / "reports/optimization_progress.json")
    (OUT / "progress-before-resume.json").write_text(
        json.dumps(progress, indent=2) + "\n", encoding="utf-8"
    )
    progress.update(
        pass_active="optimization-pass-02",
        status="RUNNING",
        priority="gaze",
        next_action=(
            "Validate metric camera normalization and compare "
            "ETH-XGaze ResNet18 on development only"
        ),
    )
    progress["pass02_resources"] = {
        "downloads_maximum_bytes": 512 * 1024**2,
        "disk_maximum_bytes": 2 * 1024**3,
        "per_process_gpu_fraction": 0.45,
        "training": False,
    }
    (ROOT / "reports/optimization_progress.json").write_text(
        json.dumps(progress, indent=2) + "\n", encoding="utf-8"
    )
    print({"protected_prior_evidence_files": len(protected), "priority": "gaze"}, flush=True)


if __name__ == "__main__":
    initialize()
