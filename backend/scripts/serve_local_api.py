"""Host API with private environment credentials and a durable media guard.

Uses the least-privileged database role. Does not download models, migrate or
delete databases, enable analysis, or return private SFU credentials to browsers.
"""

import argparse
import os
import subprocess
import sys
import time

from local_database import ROOT, database_url, local_environment


def main(camera_monitoring: bool = False) -> None:
    values = local_environment()
    os.environ.update(
        {key: value for key, value in values.items() if key.startswith("NEUROPROCTOR_")}
    )
    os.environ["PYTHONPATH"] = os.pathsep.join(
        (str(ROOT / "src"), str(ROOT.parent / "ai_services"))
    )
    os.environ["NEUROPROCTOR_AUTHORIZATION_DATABASE_URL"] = database_url(
        values, values["NEUROPROCTOR_POSTGRES_DB"], runtime=True
    )
    os.environ["NEUROPROCTOR_REDIS_URL"] = "redis://127.0.0.1:6379/0"
    os.environ["NEUROPROCTOR_MEDIA_ENABLED"] = "true"
    os.environ["NEUROPROCTOR_LIVEKIT_URL"] = "http://127.0.0.1:7880"
    journal = ROOT / "artifacts/media/host-cleanup.sqlite"
    os.environ["NEUROPROCTOR_MEDIA_GUARD_PATH"] = str(journal)
    sys.path.insert(0, str(ROOT / "src"))
    sys.path.insert(0, str(ROOT.parent / "ai_services"))
    factory = "neuroproctor.main:create_app"
    if camera_monitoring:
        # This mode must use the existing isolated monitoring Python environment.
        # The ordinary API environment deliberately has no native CV dependencies.
        sys.path.insert(0, str(ROOT.parent / "ai_services" / "ml"))
        factory = "monitoring.api:create_app"
    import uvicorn

    from neuroproctor.common.errors import ApiError
    from neuroproctor.modules.media.guard import MediaLeaseStore

    store = MediaLeaseStore(journal)
    owned_guard = None
    output = None
    try:
        try:
            store.ready()  # Reuse an independent surviving guard after API restart.
        except ApiError:
            journal.parent.mkdir(parents=True, exist_ok=True)
            output = (journal.parent / "host-guard.log").open("ab")
            owned_guard = subprocess.Popen(
                [sys.executable, "-m", "neuroproctor.modules.media.guard"],
                cwd=ROOT,
                env=os.environ.copy(),
                stdout=output,
                stderr=subprocess.STDOUT,
                creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0,
            )
            deadline = time.monotonic() + 60
            while True:
                try:
                    store.ready()
                    break
                except ApiError:
                    if owned_guard.poll() is not None or time.monotonic() >= deadline:
                        raise RuntimeError(
                            "Independent media guard did not become ready"
                        ) from None
                    time.sleep(0.1)  # Predicate polling, not an RTC connection delay.
        uvicorn.run(
            factory,
            factory=True,
            host="127.0.0.1",
            port=8000,
            access_log=False,
            log_level="warning",
        )
    finally:
        if owned_guard is not None and owned_guard.poll() is None:
            # API graceful shutdown closes signaling/participants first. Crash
            # survival remains independent; a hard-killed parent cannot run here.
            owned_guard.terminate()
            owned_guard.wait(timeout=5)
        if output is not None:
            output.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--camera-monitoring", action="store_true")
    main(parser.parse_args().camera_monitoring)
